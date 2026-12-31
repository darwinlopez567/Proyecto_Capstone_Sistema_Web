from datetime import date

from sqlalchemy.engine import Connection

from app.domain.transform import CleanData, CleanRecord, IndexRecord
from app.repositories.interfaces import CleanRepository, LoadInfo
from app.repositories.sql.bulk import run_many
from app.repositories.sql.dimensions import index_ids, name_lookup, product_id, sync_dimensions

INSERT_RESULT = """
    INSERT INTO depurado.hecho_resultado
        (carga_id, numero_fila, fecha_id, negocio_id, planta_id, linea_id, categoria_id, producto_id,
         clase_muestra_id, analisis_id, codigo_muestra, lote, fecha_analisis, resultado_texto,
         resultado_numero, cumplimiento, cumplimiento_valor, dictamen_final)
    VALUES (:load, :row, :date, :business, :plant, :line, :category, :product, :sample_class,
            :analysis, :sample_code, :lot, :analysis_date, :text, :number, :compliance,
            :value, :verdict)"""
INSERT_INDEX = """
    INSERT INTO depurado.hecho_indicador
        (carga_id, numero_fila, fecha_id, negocio_id, planta_id, linea_id, indicador_id, valor)
    VALUES (:load, :row, :date, :business, :plant, :line, :index, :value)"""


class SqlCleanRepository(CleanRepository):
    """Escribe los registros válidos en el modelo estrella de depurado."""

    def __init__(self, connection: Connection):
        self._db = connection

    def save(self, load: LoadInfo, data: CleanData) -> None:
        if data.results or data.indexes:
            sync_dimensions(self._db)
        if data.results:
            self._save_results(load, data.results)
        if data.indexes:
            self._save_indexes(load, data.indexes)

    def retire(self, load_id: int, rows: list[int]) -> None:
        for facts in ("depurado.hecho_resultado", "depurado.hecho_indicador"):
            run_many(
                self._db,
                f"""UPDATE {facts} SET vigente = 0
                WHERE carga_id = :load AND numero_fila = :row AND vigente = 1""",
                ({"load": load_id, "row": row} for row in rows),
            )

    def _save_results(self, load: LoadInfo, records: list[CleanRecord]) -> None:
        business = name_lookup(self._db, "config.negocio", "negocio_id")
        lines = name_lookup(self._db, "config.linea", "linea_id")
        classes = name_lookup(self._db, "config.clase_muestra", "clase_muestra_id")
        products: dict[str, int] = {}
        run_many(
            self._db,
            INSERT_RESULT,
            (
                {
                    "load": load.load_id,
                    "row": r.row,
                    "date": _date_id(r.sample_date),
                    "business": _find(business, r.business),
                    "plant": load.plant_id,
                    "line": _find(lines, r.line),
                    "category": load.category_id,
                    "product": product_id(self._db, products, r.product_code, r.product_description),
                    "sample_class": _find(classes, r.sample_class),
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

    def _save_indexes(self, load: LoadInfo, records: list[IndexRecord]) -> None:
        business = name_lookup(self._db, "config.negocio", "negocio_id")
        lines = name_lookup(self._db, "config.linea", "linea_id")
        indexes = index_ids(self._db, load.category_id, list(dict.fromkeys(r.column for r in records)))
        run_many(
            self._db,
            INSERT_INDEX,
            (
                {
                    "load": load.load_id,
                    "row": r.row,
                    "date": _date_id(r.sample_date),
                    "business": _find(business, r.business),
                    "plant": load.plant_id,
                    "line": _find(lines, r.line),
                    "index": indexes[r.column],
                    "value": r.value,
                }
                for r in records
            ),
        )


def _find(lookup: dict[str, int], value: str | None) -> int | None:
    return lookup.get(value.casefold()) if value else None


def _date_id(day: date) -> int:
    return int(day.strftime("%Y%m%d"))


def _short(value: str | None, length: int) -> str | None:
    return value[:length] if value else None
