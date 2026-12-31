# Revisión de un borrador antes de publicarlo: lo que impide publicar
# (problemas) y lo que conviene revisar (avisos).

import re
from dataclasses import dataclass, field

from apps.structures.models import ColumnRole, DataType
from core.models import Category

from .sql_fields import connect_columns

# Columnas numéricas que solo repiten la fecha; el servicio ELT usa el mismo criterio.
CALENDAR_COLUMN = re.compile(r"(?:n[°º.]?\s*)?(?:año|mes|semana|día|dia)", re.IGNORECASE)
DATE_ROLES = (ColumnRole.SAMPLING_DATE, ColumnRole.ANALYSIS_DATE)


@dataclass
class StructureReview:
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    sql_ok: str = ""

    @property
    def can_publish(self) -> bool:
        return not self.problems


def index_columns(category: Category, columns: list) -> list[str]:
    """Columnas que se guardan como índices: las numéricas sin rol de una categoría de indicadores."""
    if category.kind != Category.Kind.INDICATOR:
        return []
    return [
        c.name
        for c in columns
        if c.data_type == DataType.NUMBER and not c.role and not CALENDAR_COLUMN.fullmatch(c.name.strip())
    ]


def _check_roles(review: StructureReview, category: Category, columns: list) -> None:
    roles = {c.role: c for c in columns if c.role}
    if ColumnRole.SAMPLING_DATE not in roles:
        hint = " En los índices es la columna Fecha." if category.kind == Category.Kind.INDICATOR else ""
        review.problems.append(
            "Falta la columna con el rol «Fecha de muestreo»: sin ella no se ubican los datos "
            f"en el periodo.{hint}"
        )
    if ColumnRole.PLANT not in roles:
        review.problems.append(
            "Falta la columna con el rol «Planta»: sin ella no se sabe de qué planta es cada fila."
        )
    for role in DATE_ROLES:
        column = roles.get(role)
        if column and column.data_type != DataType.DATE:
            review.problems.append(
                f"La columna «{column.name}» tiene el rol «{role.label}» y debe ser de tipo Fecha."
            )
    verdict = roles.get(ColumnRole.FINAL_VERDICT)
    if verdict and verdict.data_type != DataType.COMPLIANCE:
        review.problems.append(
            f"La columna «{verdict.name}» es el dictamen final y debe ser de tipo Cumplimiento (C/NC)."
        )


def _check_analyses(review: StructureReview, category: Category, columns: list, analyses: list) -> set[str]:
    """Revisa que las columnas de cada análisis existan; devuelve las columnas usadas."""
    by_name = {c.name.casefold(): c for c in columns}
    used = set()
    for analysis in analyses:
        for label, name in (
            ("resultado", analysis.result_column),
            ("cumplimiento", analysis.compliance_column),
        ):
            column = by_name.get(name.casefold()) if name else None
            if name and column is None:
                review.problems.append(
                    f"El análisis «{analysis.name}» usa la columna de {label} «{name}», "
                    "que no existe en esta versión."
                )
            elif column is not None:
                used.add(column.name)
                if label == "cumplimiento" and column.data_type != DataType.COMPLIANCE:
                    review.problems.append(
                        f"La columna «{name}» del análisis «{analysis.name}» debe ser de tipo C/NC."
                    )
        if category.kind == Category.Kind.COMPLIANCE and not analysis.compliance_column:
            review.warnings.append(
                f"El análisis «{analysis.name}» no tiene columna C/NC y no tendrá % de cumplimiento."
            )
    return used


def review_structure(category: Category, columns: list, analyses: list) -> StructureReview:
    review = StructureReview()
    if not columns:
        review.problems.append("La estructura no tiene columnas.")
        return review
    _check_roles(review, category, columns)
    if category.kind == Category.Kind.INDICATOR:
        if not index_columns(category, columns):
            review.problems.append("Ninguna columna es un índice: ponga el tipo Número en las que lo sean.")
    else:
        used = _check_analyses(review, category, columns, analyses)
        loose = [
            f"«{c.name}»"
            for c in columns
            if c.data_type == DataType.COMPLIANCE
            and c.name not in used
            and c.role != ColumnRole.FINAL_VERDICT
        ]
        if loose:
            review.warnings.append("Columnas C/NC sin análisis asociado: " + ", ".join(loose) + ".")
    if not any(c.required for c in columns):
        review.warnings.append("Ninguna columna es obligatoria.")
    _check_sql(review, category, columns)
    return review


def short_list(names: list[str], limit: int = 10) -> str:
    shown = ", ".join(f"«{name}»" for name in names[:limit])
    return shown + (f" y {len(names) - limit} más" if len(names) > limit else "")


def _check_sql(review: StructureReview, category: Category, columns: list) -> None:
    """Avisa qué columnas no se conectan con un campo de la tabla SQL de julio de la categoría."""
    connection = connect_columns(
        category, [c.name for c in columns], {c.name: c.powerbi_name for c in columns}
    )
    if connection is None:
        return
    table = connection.table
    if connection.missing:
        review.warnings.append(
            f"Columnas sin campo en la tabla SQL {table}: {short_list(connection.missing)}. "
            "Revise el nombre en el Excel o elija el campo en «Conexión Excel con SQL»."
        )
    if connection.unused:
        review.warnings.append(
            f"{len(connection.unused)} campos de la tabla SQL {table} no tienen columna: "
            f"{short_list(connection.unused)}."
        )
    renamed = [
        c.name for c in columns if c.name in connection.fields and c.powerbi_name != connection.fields[c.name]
    ]
    if renamed:
        review.warnings.append(
            f"Columnas que aún no guardan su campo SQL: {short_list(renamed)}. "
            "Guárdelas en «Conexión Excel con SQL»."
        )
    if connection.complete and not renamed:
        review.sql_ok = f"Todas las columnas se conectan con su campo de la tabla SQL {table}."
