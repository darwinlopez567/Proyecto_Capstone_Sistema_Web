from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.repositories.interfaces import LoadInfo, LoadRepository, LoadResult


class SqlLoadRepository(LoadRepository):
    def __init__(self, connection: Connection):
        self._db = connection

    def get(self, load_id: int) -> LoadInfo:
        row = self._db.execute(
            text(
                "SELECT carga_id, planta_id, categoria_id, archivo_original_id, usuario_id "
                "FROM crudo.carga WHERE carga_id = :id"
            ),
            {"id": load_id},
        ).one()
        return LoadInfo(*row)

    def set_status(self, load_id: int, status: str, message: str | None = None) -> None:
        self._db.execute(
            text("UPDATE crudo.carga SET estado = :status, mensaje = :message WHERE carga_id = :id"),
            {"status": status, "message": message, "id": load_id},
        )

    def finish(self, load_id: int, result: LoadResult) -> None:
        self._db.execute(
            text("""
            UPDATE crudo.carga SET estado = :status, mensaje = :message, total_filas = :total,
                filas_validas = :valid, filas_rechazadas = :rejected, filas_con_advertencia = :warnings,
                archivo_errores_id = :error_file, estructura_version_id = :structure,
                regla_version_id = :rules, procesado_en = SYSDATETIME()
            WHERE carga_id = :id"""),
            {
                "status": result.status,
                "message": result.message,
                "total": result.total_rows,
                "valid": result.valid_rows,
                "rejected": result.rejected_rows,
                "warnings": result.warning_rows,
                "error_file": result.error_file_id,
                "structure": result.structure_version_id,
                "rules": result.rule_version_id,
                "id": load_id,
            },
        )
