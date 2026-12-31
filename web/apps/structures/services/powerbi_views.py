# Vista de cada categoría para el tablero de Power BI: una fila por cada fila
# válida de las cargas vigentes, con las columnas del Excel y los nombres que
# usa el tablero. Se vuelve a crear al publicar o activar una versión.

from django.db import connection

from apps.structures.models import ColumnRole, DataType, StructureColumn
from core.models import Category

from .powerbi_names import default_column_name, default_view_name
from .sql_fields import july_table

VALID_STATES = "'VALIDADA', 'CON_ERRORES'"
COMPLIANCE = (
    ("C", ("C", "CUMPLE", "SI CUMPLE", "SÍ CUMPLE")),
    ("NC", ("NC", "NO CUMPLE", "N/C")),
    ("N/A", ("NA", "N/A", "NO APLICA", "-")),
)


def quote_name(name: str) -> str:
    return "[" + name.replace("]", "]]") + "]"


def quote_text(text: str) -> str:
    return "N'" + text.replace("'", "''") + "'"


def view_name(category: Category) -> str:
    """Vista elegida; si no hay, la tabla de julio de la categoría, con los nombres del modelo de julio."""
    if category.powerbi_view:
        return category.powerbi_view
    table = july_table(category)
    return table[0] if table else default_view_name(category.name)


def _compliance(value: str) -> str:
    cases = " ".join(
        f"WHEN {value} IN ({', '.join(quote_text(t) for t in texts)}) THEN {quote_text(result)}"
        for result, texts in COMPLIANCE
    )
    return f"CAST(CASE {cases} ELSE {value} END AS NVARCHAR(5))"


def _expression(column: StructureColumn, alias: str, indicator: bool) -> str:
    value = f"d.{alias}"
    clean = f"UPPER(LTRIM(RTRIM({value})))"
    if column.data_type == DataType.COMPLIANCE:
        return _compliance(clean)
    if column.role == ColumnRole.SAMPLING_DATE or (indicator and column.data_type == DataType.DATE):
        return f"COALESCE(TRY_CONVERT(DATE, LEFT({value}, 10), 23), TRY_CONVERT(DATE, {value}, 103))"
    if indicator and column.data_type == DataType.NUMBER:
        return f"TRY_CONVERT(DECIMAL(18, 4), REPLACE({value}, ',', '.'))"
    return f"CAST({value} AS NVARCHAR(400))"


def build_view_sql(category: Category, columns: list[StructureColumn]) -> str:
    indicator = category.kind == Category.Kind.INDICATOR
    picks, outputs = [], []
    for index, column in enumerate(columns, start=1):
        alias = f"c{index}"
        target = column.powerbi_name or default_column_name(column.name)
        picks.append(f"MAX(CASE WHEN j.k = {quote_text(column.name)} THEN j.v END) AS {alias}")
        outputs.append(f"{_expression(column, alias, indicator)} AS {quote_name(target)}")
    return (
        f"CREATE OR ALTER VIEW dbo.{quote_name(view_name(category))} AS\n"
        f"SELECT\n    " + ",\n    ".join(outputs) + "\n"
        "FROM crudo.fila f\n"
        "JOIN crudo.carga c ON c.carga_id = f.carga_id\n"
        "CROSS APPLY (\n    SELECT " + ",\n        ".join(picks) + "\n"
        "    FROM (SELECT LTRIM(RTRIM([key])) AS k, [value] AS v FROM OPENJSON(f.datos)) j\n) d\n"
        f"WHERE c.categoria_id = {int(category.pk)} AND c.vigente = 1 AND f.vigente = 1 AND f.es_valida = 1\n"
        f"    AND c.estado IN ({VALID_STATES})"
    )


class PowerBIViews:
    """Crea, actualiza o quita las vistas en SQL Server; en otra base no hace nada."""

    def _execute(self, sql: str) -> None:
        if connection.vendor != "microsoft":
            return
        with connection.cursor() as cursor:
            cursor.execute(sql)

    def refresh(self, category: Category) -> str | None:
        current = StructureColumn.objects.filter(version__category=category, version__is_current=True)
        columns = list(current.order_by("order"))
        if not columns:
            return None
        sql = build_view_sql(category, columns)
        self._execute(sql)
        return sql

    def drop(self, name: str) -> None:
        self._execute(f"DROP VIEW IF EXISTS dbo.{quote_name(name)}")

    def table_exists(self, name: str) -> bool:
        """Indica si ya hay una tabla con ese nombre (por ejemplo, una del sistema)."""
        if connection.vendor != "microsoft":
            return False
        with connection.cursor() as cursor:
            cursor.execute("SELECT 1 FROM sys.objects WHERE name = %s AND type = 'U'", [name])
            return cursor.fetchone() is not None
