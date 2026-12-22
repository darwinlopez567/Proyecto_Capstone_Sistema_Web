# Implementación de AuditLogger que guarda cada acción en auditoria.bitacora.

import json

from apps.audit.repositories import AuditLogRepository
from core.interfaces import AuditEntry, AuditLogger
from core.request_context import current_request


class DatabaseAuditLogger(AuditLogger):
    def __init__(self, repository: AuditLogRepository | None = None):
        self.repository = repository or AuditLogRepository()

    def log(self, entry: AuditEntry) -> None:
        request = current_request()
        self.repository.add(
            user_id=entry.user_id,
            user_email=self._email(entry.user_id, request),
            module=entry.module,
            action=entry.action,
            entity=entry.entity,
            entity_id=entry.entity_id,
            old_value=entry.old_value,
            new_value=entry.new_value,
            ip_address=request.ip_address if request else None,
            revert_data=json.dumps(entry.revert, ensure_ascii=False) if entry.revert else None,
            reverts_id=entry.reverts_id,
        )

    def _email(self, user_id, request) -> str | None:
        if user_id is None:
            return None
        if request and request.user_id == user_id:
            return request.user_email
        return self.repository.email_of(user_id)
