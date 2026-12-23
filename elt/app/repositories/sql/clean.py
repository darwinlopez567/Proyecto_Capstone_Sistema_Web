from sqlalchemy.engine import Connection

from app.domain.transform import CleanRecord
from app.repositories.interfaces import CleanRepository, LoadInfo
from app.repositories.sql.bulk import insert_many
from app.repositories.sql.dimensions import name_lookup, product_id, sync_dimensions

INSERT = """
    INSERT INTO depurado.hecho_resultado
        (carga_id, numero_fila, fecha_id, negocio_id, planta_id, linea_id, categoria_id, producto_id,
         clase_muestra_id, analisis_id, codigo_muestra, lote, fecha_analisis, resultado_texto,
         resultado_numero, cumplimiento, cumplimiento_valor, dictamen_final)
    VALUES (:load, :row, :date, :business, :plant, :line, :category, :product, :sample_class,
            :analysis, :sample_code, :lot, :analysis_date, :text, :number, :compliance,
            :value, :verdict)"""


class SqlCleanRepository(CleanRepository):
    """Escribe los registros válidos en el modelo estrella de depurado."""

    def __init__(self, connection: Connection):
        self._db = connection

    def save_records(self, load: LoadInfo, records: list[CleanRecord]) -> None:
        if not records:
            return
        sync_dimensions(self._db)
        business = name_lookup(self._db, "config.negocio", "negocio_id")
        lines = name_lookup(self._db, "config.linea", "linea_id")
        classes = name_lookup(self._db, "config.clase_muestra", "clase_muestra_id")
        products: dict[str, int] = {}

        def find(lookup, value):
            return lookup.get(value.casefold()) if value else None

        insert_many(
            self._db,
            INSERT,
            (
                {
                    "load": load.load_id,
                    "row": r.row,
                    "date": int(r.sample_date.strftime("%Y%m%d")),
                    "business": find(business, r.business),
                    "plant": load.plant_id,
                    "line": find(lines, r.line),
                    "category": load.category_id,
                    "product": product_id(self._db, products, r.product_code, r.product_description),
                    "sample_class": find(classes, r.sample_class),
                    "analysis": r.analysis_id,
                    "sample_code": _short(r.sample_code, 60),
                    "lot": _short(r.lot, 60),
                    "analysis_date": r.analysis_date,
                    "text": _short(r.result_text, 100),
                    "number": r.result_number,
                    "compliance": r.compliance,
                    "value": r.compliance_value,
                    "verdict": r.final_verdict,
                }
                for r in records
            ),
        )


def _short(value: str | None, length: int) -> str | None:
    return value[:length] if value else None
