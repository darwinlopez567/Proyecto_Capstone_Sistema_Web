import json

from sqlalchemy.engine import Connection

from app.domain.models import Violation
from app.repositories.interfaces import RawRepository, RawRow
from app.repositories.sql.bulk import insert_many


class SqlRawRepository(RawRepository):
    """Esquema crudo: filas tal como llegaron (JSON) y errores de validación."""

    def __init__(self, connection: Connection):
        self._db = connection

    def save_rows(self, load_id: int, rows: list[RawRow]) -> None:
        insert_many(
            self._db,
            """INSERT INTO crudo.fila (carga_id, numero_fila, datos, fecha_muestreo, es_valida)
            VALUES (:load, :row, :data, :date, :valid)""",
            (
                {
                    "load": load_id,
                    "row": row.number,
                    "data": json.dumps(row.data, ensure_ascii=False),
                    "date": row.sample_date,
                    "valid": row.is_valid,
                }
                for row in rows
            ),
        )

    def save_violations(self, load_id: int, violations: list[Violation]) -> None:
        insert_many(
            self._db,
            """INSERT INTO crudo.error_validacion
                (carga_id, numero_fila, columna, regla_id, severidad, valor, motivo, correccion)
            VALUES (:load, :row, :column, :rule, :severity, :value, :reason, :correction)""",
            (
                {
                    "load": load_id,
                    "row": v.row,
                    "column": v.column,
                    "rule": v.rule_id,
                    "severity": v.severity.value,
                    "value": (v.value or "")[:500] or None,
                    "reason": v.reason[:500],
                    "correction": (v.correction or "")[:500] or None,
                }
                for v in violations
            ),
        )
