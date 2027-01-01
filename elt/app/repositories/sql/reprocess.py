from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.domain.comparison import LoadComparison, ProblemKey, RowChange
from app.repositories.interfaces import LoadInfo, ReprocessInfo, ReprocessRepository, StoredLoad
from app.repositories.sql.bulk import run_many

SELECT_LOAD = """
    SELECT c.carga_id, c.planta_id, c.categoria_id, c.archivo_original_id, c.usuario_id, p.nombre,
        c.periodo_inicio, c.periodo_fin, c.estructura_version_id, a.nombre
    FROM crudo.carga c JOIN config.planta p ON p.planta_id = c.planta_id
    LEFT JOIN crudo.archivo a ON a.archivo_id = c.archivo_original_id"""


class SqlReprocessRepository(ReprocessRepository):
    """Reprocesos con otra versión de reglas y su comparación (crudo.reproceso)."""

    def __init__(self, connection: Connection):
        self._db = connection

    def claim(self, reprocess_id: int, status: str, next_status: str) -> ReprocessInfo | None:
        # El UPDATE decide quién lo ejecuta: un segundo clic ya no encuentra el estado esperado.
        row = self._db.execute(
            text("""
            UPDATE crudo.reproceso SET estado = :next, avance = 0, mensaje = 'En espera'
            OUTPUT INSERTED.reproceso_id, INSERTED.categoria_id, INSERTED.regla_version_id,
                INSERTED.usuario_id
            WHERE reproceso_id = :id AND estado = :status"""),
            {"id": reprocess_id, "status": status, "next": next_status},
        ).one_or_none()
        return ReprocessInfo(*row) if row else None

    def current_loads(self, category_id: int) -> list[StoredLoad]:
        return self._loads(
            """WHERE c.categoria_id = :id AND c.vigente = 1 AND c.estado IN ('VALIDADA', 'CON_ERRORES')
                AND c.estructura_version_id IS NOT NULL
                AND EXISTS (SELECT 1 FROM crudo.fila f WHERE f.carga_id = c.carga_id AND f.vigente = 1)""",
            category_id,
        )

    def compared_loads(self, reprocess_id: int) -> list[StoredLoad]:
        return self._loads(
            """JOIN crudo.reproceso_carga r ON r.carga_id = c.carga_id WHERE r.reproceso_id = :id""",
            reprocess_id,
        )

    def _loads(self, condition: str, ident: int) -> list[StoredLoad]:
        rows = self._db.execute(text(f"{SELECT_LOAD} {condition} ORDER BY c.carga_id"), {"id": ident})
        return [StoredLoad(LoadInfo(*row[:8]), row[8], row[9] or "carga.xlsx") for row in rows]

    def save_load(self, reprocess_id: int, load_id: int, result: LoadComparison) -> None:
        self._db.execute(
            text("""
            INSERT INTO crudo.reproceso_carga
                (reproceso_id, carga_id, regla_version_anterior_id, filas, validas_antes, validas_despues,
                 advertencias_antes, advertencias_despues, rechazadas_nuevas, recuperadas)
            SELECT :id, carga_id, regla_version_id, :rows, :valid_before, :valid_after,
                :warnings_before, :warnings_after, :rejected, :recovered
            FROM crudo.carga WHERE carga_id = :load"""),
            {
                "id": reprocess_id,
                "load": load_id,
                "rows": result.rows,
                "valid_before": result.valid_before,
                "valid_after": result.valid_after,
                "warnings_before": result.warnings_before,
                "warnings_after": result.warnings_after,
                "rejected": len(result.rejected_now),
                "recovered": len(result.recovered),
            },
        )
        run_many(
            self._db,
            """INSERT INTO crudo.reproceso_fila (reproceso_id, carga_id, numero_fila, valida_antes, motivo)
            VALUES (:id, :load, :row, :valid, :reason)""",
            (
                {
                    "id": reprocess_id,
                    "load": load_id,
                    "row": change.row,
                    "valid": change.was_valid,
                    "reason": change.reason,
                }
                for change in result.changes
            ),
        )

    def save_problems(self, reprocess_id: int, problems: dict[ProblemKey, tuple[int, int]]) -> None:
        run_many(
            self._db,
            """INSERT INTO crudo.reproceso_motivo
                (reproceso_id, columna, tipo_regla, filas_antes, filas_despues)
            VALUES (:id, :column, :type, :before, :after)""",
            (
                {"id": reprocess_id, "column": column, "type": kind, "before": before, "after": after}
                for (column, kind), (before, after) in problems.items()
            ),
        )

    def row_count(self, reprocess_id: int, load_id: int) -> int:
        return self._db.execute(
            text("SELECT filas FROM crudo.reproceso_carga WHERE reproceso_id = :id AND carga_id = :load"),
            {"id": reprocess_id, "load": load_id},
        ).scalar_one()

    def changes(self, reprocess_id: int, load_id: int) -> list[RowChange]:
        rows = self._db.execute(
            text("""
            SELECT numero_fila, valida_antes, motivo FROM crudo.reproceso_fila
            WHERE reproceso_id = :id AND carga_id = :load ORDER BY numero_fila"""),
            {"id": reprocess_id, "load": load_id},
        )
        return [RowChange(row[0], bool(row[1]), row[2]) for row in rows]

    def set_progress(self, reprocess_id: int, percent: int, message: str) -> None:
        self._db.execute(
            text("UPDATE crudo.reproceso SET avance = :p, mensaje = :m WHERE reproceso_id = :id"),
            {"p": percent, "m": message, "id": reprocess_id},
        )

    def finish(self, reprocess_id: int, status: str, message: str | None = None) -> None:
        self._db.execute(
            text("""
            UPDATE crudo.reproceso SET estado = :status, mensaje = :message, avance = 100,
                comparado_en = CASE WHEN :status = 'COMPARADO' THEN SYSUTCDATETIME() ELSE comparado_en END,
                aplicado_en = CASE WHEN :status = 'APLICADO' THEN SYSUTCDATETIME() ELSE aplicado_en END
            WHERE reproceso_id = :id"""),
            {"status": status, "message": message, "id": reprocess_id},
        )

    def fail_running(self, message: str) -> None:
        self._db.execute(
            text("""
            UPDATE crudo.reproceso SET estado = 'FALLIDO', mensaje = :message
            WHERE estado IN ('PENDIENTE', 'COMPARANDO', 'APLICANDO')"""),
            {"message": message},
        )
