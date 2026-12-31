from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.repositories.interfaces import AuditRepository


class SqlAuditRepository(AuditRepository):
    """Registra en la bitácora (auditoria.bitacora) las acciones del servicio ELT."""

    def __init__(self, connection: Connection):
        self._db = connection

    def log(
        self,
        user_id: int | None,
        action: str,
        entity_id: str,
        new_value: str,
        module: str = "carga",
        entity: str = "carga",
    ) -> None:
        self._db.execute(
            text("""
            INSERT INTO auditoria.bitacora (usuario_id, modulo, accion, entidad, entidad_id, valor_nuevo)
            VALUES (:user, :module, :action, :entity, :id, :value)"""),
            {
                "user": user_id,
                "module": module,
                "action": action,
                "entity": entity,
                "id": entity_id,
                "value": new_value,
            },
        )
