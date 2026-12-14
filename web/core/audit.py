# Punto único para obtener la bitácora; la implementación se define en settings.

import logging

from django.conf import settings
from django.utils.module_loading import import_string

from core.interfaces import AuditEntry, AuditLogger

logger = logging.getLogger("auditoria")


class LoggingAuditLogger(AuditLogger):
    def log(self, entry: AuditEntry) -> None:
        logger.info(
            "%s | %s | %s | usuario=%s | %s",
            entry.module,
            entry.action,
            entry.entity,
            entry.user_id,
            entry.new_value or "",
        )


def get_audit_logger() -> AuditLogger:
    return import_string(settings.AUDIT_LOGGER_CLASS)()
