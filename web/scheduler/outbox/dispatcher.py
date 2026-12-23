# Envía los correos pendientes y registra el resultado de cada uno.

import json
import logging

from django.utils import timezone

from core.interfaces import AuditEntry, AuditLogger, EmailMessage, EmailSender, FileStorage
from core.models import OutboxEmail

logger = logging.getLogger(__name__)


class OutboxDispatcher:
    def __init__(
        self,
        sender: EmailSender,
        storage: FileStorage,
        audit: AuditLogger,
        max_attempts: int,
        batch_size: int = 50,
    ):
        self.sender = sender
        self.storage = storage
        self.audit = audit
        self.max_attempts = max_attempts
        self.batch_size = batch_size

    def dispatch_pending(self) -> int:
        """Intenta enviar un lote de pendientes y devuelve cuántos salieron."""
        pending = OutboxEmail.objects.filter(status=OutboxEmail.Status.PENDING)[: self.batch_size]
        return sum(self._send(email) for email in pending)

    def _send(self, email: OutboxEmail) -> bool:
        email.attempts += 1
        try:
            self.sender.send(self._message(email))
        except Exception as error:
            email.last_error = str(error)[:500]
            if email.attempts >= self.max_attempts:
                email.status = OutboxEmail.Status.FAILED
            email.save(update_fields=["attempts", "last_error", "status"])
            logger.warning("No se pudo enviar el correo %s: %s", email.pk, error)
            return False
        email.status = OutboxEmail.Status.SENT
        email.sent_at = timezone.now()
        email.last_error = ""
        email.save(update_fields=["attempts", "last_error", "status", "sent_at"])
        if email.audit:
            self.audit.log(AuditEntry(**json.loads(email.audit)))
        return True

    def _message(self, email: OutboxEmail) -> EmailMessage:
        return EmailMessage(
            to=email.recipients,
            subject=email.subject,
            body=email.body,
            html_body=email.html_body,
            attachments=[
                (item.name, self.storage.get(item.file_id).content) for item in email.attachments.all()
            ],
        )
