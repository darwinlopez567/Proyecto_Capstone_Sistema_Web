# Registro en la bitácora de las acciones sobre usuarios.

import json

from core.interfaces import AuditEntry, AuditLogger
from core.modules import Module
from core.revert import payload

# Valor por defecto de before: la acción no se puede revertir.
NOT_REVERTIBLE = object()


def _to_json(data: dict | None) -> str | None:
    return json.dumps(data, ensure_ascii=False) if data else None


def log_user_action(
    audit: AuditLogger, admin, action: str, user, old=None, new=None, before=NOT_REVERTIBLE
) -> None:
    """before: instantánea previa (core.revert) o None si el usuario se acaba de crear."""
    revert = None if before is NOT_REVERTIBLE else payload("usuario", user.pk, before)
    entry = AuditEntry(
        admin.pk, Module.USERS, action, "usuario", str(user.pk), _to_json(old), _to_json(new), revert=revert
    )
    audit.log(entry)
