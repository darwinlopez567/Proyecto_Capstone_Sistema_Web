# Registro en la bitácora de las acciones sobre usuarios.

import json

from core.interfaces import AuditEntry, AuditLogger
from core.modules import Module


def _to_json(data: dict | None) -> str | None:
    return json.dumps(data, ensure_ascii=False) if data else None


def log_user_action(audit: AuditLogger, admin, action: str, user, old=None, new=None) -> None:
    entry = AuditEntry(admin.pk, Module.USERS, action, "usuario", str(user.pk), _to_json(old), _to_json(new))
    audit.log(entry)
