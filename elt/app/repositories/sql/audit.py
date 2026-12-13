from sqlalchemy import text
from sqlalchemy.engine import Connection

from app.repositories.interfaces import AuditRepository


class SqlAuditRepository(AuditRepository):
    """Registra en la bitácora (auditoria.bitacora) las acciones del servicio ELT."""

    def __init__(self, connection: Connection):
        self._db = connection

    def log(self, user_id: int | None, action: str, entity_id: str, new_value: str) -> None:
        self._db.execute(
            text("""
            INSERT INTO auditoria.bitacora (usuario_id, modulo, accion, entidad, entidad_id, valor_nuevo)
            VALUES (:user, 'uploads', :action, 'carga', :entity, :value)"""),
            {"user": user_id, "action": action, "entity": entity_id, "value": new_value},
        )
