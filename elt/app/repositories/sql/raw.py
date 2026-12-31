import json

from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.domain.models import Severity, Violation
from app.repositories.interfaces import RawRepository, RawRow, StoredRow
from app.repositories.sql.bulk import run_many


class SqlRawRepository(RawRepository):
    """Esquema crudo: filas tal como llegaron (JSON) y errores de validación."""

    def __init__(self, connection: Connection):
        self._db = connection

    def save_rows(self, load_id: int, rows: list[RawRow]) -> None:
        run_many(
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
        run_many(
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

    def rows(self, load_id: int) -> list[StoredRow]:
        rows = self._db.execute(
            text("""
            SELECT numero_fila, datos, es_valida, vigente FROM crudo.fila
            WHERE carga_id = :load ORDER BY numero_fila"""),
            {"load": load_id},
        )
        return [StoredRow(r[0], json.loads(r[1]), bool(r[2]), bool(r[3])) for r in rows]

    def current_rows(self, load_id: int) -> dict[int, bool]:
        rows = self._db.execute(
            text("SELECT numero_fila, es_valida FROM crudo.fila WHERE carga_id = :load AND vigente = 1"),
            {"load": load_id},
        )
        return {number: bool(valid) for number, valid in rows}

    def violations(self, load_id: int) -> list[Violation]:
        rows = self._db.execute(
            text("""
            SELECT numero_fila, columna, severidad, motivo, valor, correccion, regla_id
            FROM crudo.error_validacion WHERE carga_id = :load ORDER BY error_id"""),
            {"load": load_id},
        )
        return [Violation(r[0], r[1], Severity(r[2]), r[3], r[4], r[5], r[6]) for r in rows]

    def replace_violations(self, load_id: int, violations: list[Violation]) -> None:
        self._db.execute(
            text("""
            DELETE e FROM crudo.error_validacion e
            JOIN crudo.fila f ON f.carga_id = e.carga_id AND f.numero_fila = e.numero_fila
            WHERE e.carga_id = :load AND f.vigente = 1"""),
            {"load": load_id},
        )
        self.save_violations(load_id, violations)

    def set_valid(self, load_id: int, rows: list[int], is_valid: bool) -> None:
        run_many(
            self._db,
            "UPDATE crudo.fila SET es_valida = :valid WHERE carga_id = :load AND numero_fila = :row",
            ({"valid": is_valid, "load": load_id, "row": row} for row in rows),
        )
