# Envía los correos pendientes y registra el resultado de cada uno.

import logging

from django.utils import timezone

from core.interfaces import EmailMessage, EmailSender
from core.models import OutboxEmail

logger = logging.getLogger(__name__)


class OutboxDispatcher:
    def __init__(self, sender: EmailSender, max_attempts: int, batch_size: int = 50):
        self.sender = sender
        self.max_attempts = max_attempts
        self.batch_size = batch_size

    def dispatch_pending(self) -> int:
        """Intenta enviar un lote de pendientes y devuelve cuántos salieron."""
        pending = OutboxEmail.objects.filter(status=OutboxEmail.Status.PENDING)[: self.batch_size]
        return sum(self._send(email) for email in pending)

    def _send(self, email: OutboxEmail) -> bool:
        email.attempts += 1
        message = EmailMessage(
            to=email.recipients, subject=email.subject, body=email.body, html_body=email.html_body
        )
        try:
            self.sender.send(message)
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
        return True
