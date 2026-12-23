# Tarea que envía los correos pendientes del outbox.

import logging

from django.db import close_old_connections

from core.audit import get_audit_logger
from core.infrastructure import DatabaseFileStorage, SmtpEmailSender
from core.parameters import get_int_parameter
from scheduler.outbox import OutboxDispatcher

logger = logging.getLogger(__name__)


def send_pending_emails() -> None:
    close_old_connections()
    dispatcher = OutboxDispatcher(
        SmtpEmailSender(),
        DatabaseFileStorage(),
        get_audit_logger(),
        max_attempts=get_int_parameter("intentos_envio_correo", 5),
    )
    sent = dispatcher.dispatch_pending()
    if sent:
        logger.info("Correos enviados: %s", sent)
