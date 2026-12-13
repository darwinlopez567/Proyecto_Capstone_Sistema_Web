import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.domain.models import Violation
from app.repositories.interfaces import RawRepository


class SqlRawRepository(RawRepository):
    """Esquema crudo: filas tal como llegaron (JSON) y errores de validación."""

    def __init__(self, connection: Connection):
        self._db = connection

    def save_rows(self, load_id: int, rows: list[tuple[int, dict]]) -> None:
        if not rows:
            return
        self._db.execute(
            text("INSERT INTO crudo.fila (carga_id, numero_fila, datos) VALUES (:load, :row, :data)"),
            [
                {"load": load_id, "row": n, "data": json.dumps(values, ensure_ascii=False)}
                for n, values in rows
            ],
        )

    def mark_valid_rows(self, load_id: int, valid_rows: set[int]) -> None:
        self._db.execute(
            text("UPDATE crudo.fila SET es_valida = 0 WHERE carga_id = :load"), {"load": load_id}
        )
        if valid_rows:
            self._db.execute(
                text("UPDATE crudo.fila SET es_valida = 1 WHERE carga_id = :load AND numero_fila = :row"),
                [{"load": load_id, "row": row} for row in sorted(valid_rows)],
            )

    def save_violations(self, load_id: int, violations: list[Violation]) -> None:
        if not violations:
            return
        self._db.execute(
            text("""
            INSERT INTO crudo.error_validacion
                (carga_id, numero_fila, columna, regla_id, severidad, valor, motivo, correccion)
            VALUES (:load, :row, :column, :rule, :severity, :value, :reason, :correction)"""),
            [
                {
                    "load": load_id,
                    "row": v.row,
                    "column": v.column,
                    "rule": v.rule_id,
                    "severity": v.severity.value,
                    "value": (v.value or "")[:500] or None,
                    "reason": v.reason[:500],
                    "correction": v.correction,
                }
                for v in violations
            ],
        )
