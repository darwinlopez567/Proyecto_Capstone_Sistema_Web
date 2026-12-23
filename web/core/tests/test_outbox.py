import json

import pytest
from django.core import mail

from core.audit import LoggingAuditLogger
from core.infrastructure import DatabaseFileStorage, SmtpEmailSender
from core.interfaces import AuditEntry, AuditLogger, EmailSender
from core.models import OutboxAttachment, OutboxEmail
from core.parameters import get_int_parameter
from scheduler.outbox import OutboxDispatcher


class FakeSender(EmailSender):
    def __init__(self, fail=False):
        self.fail = fail
        self.sent = []

    def send(self, message):
        if self.fail:
            raise ConnectionError("SMTP no disponible")
        self.sent.append(message)


def dispatcher_for(sender, max_attempts, audit=None):
    return OutboxDispatcher(sender, DatabaseFileStorage(), audit or LoggingAuditLogger(), max_attempts)


def pending(**fields):
    data = {"to": "a@pronaca.com, b@pronaca.com", "subject": "Asunto", "body": "Texto"}
    return OutboxEmail.objects.create(**{**data, **fields})


@pytest.mark.django_db
def test_sends_pending_and_marks_as_sent():
    email = pending()
    sender = FakeSender()

    assert dispatcher_for(sender, max_attempts=3).dispatch_pending() == 1

    email.refresh_from_db()
    assert email.status == OutboxEmail.Status.SENT
    assert email.sent_at is not None
    assert sender.sent[0].to == ["a@pronaca.com", "b@pronaca.com"]


@pytest.mark.django_db
def test_failed_email_stays_pending_until_max_attempts():
    email = pending()
    dispatcher = dispatcher_for(FakeSender(fail=True), max_attempts=2)

    dispatcher.dispatch_pending()
    email.refresh_from_db()
    assert email.status == OutboxEmail.Status.PENDING
    assert "SMTP" in email.last_error

    dispatcher.dispatch_pending()
    email.refresh_from_db()
    assert email.status == OutboxEmail.Status.FAILED
    assert email.attempts == 2


@pytest.mark.django_db
def test_sent_emails_are_not_sent_again():
    pending(status=OutboxEmail.Status.SENT)
    assert dispatcher_for(FakeSender(), max_attempts=3).dispatch_pending() == 0


@pytest.mark.django_db
def test_smtp_sender_uses_django_mail(settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    pending(html_body="<p>Texto</p>")
    dispatcher_for(SmtpEmailSender(), max_attempts=3).dispatch_pending()
    assert mail.outbox[0].alternatives[0].content == "<p>Texto</p>"


@pytest.mark.django_db
def test_parameter_uses_default_when_table_is_missing():
    assert get_int_parameter("intentos_envio_correo", 7) == 7


class FakeAudit(AuditLogger):
    def __init__(self):
        self.entries = []

    def log(self, entry):
        self.entries.append(entry)


@pytest.mark.django_db
def test_attachments_go_with_the_email_and_it_is_audited_when_sent():
    email = pending(
        audit=json.dumps({"user_id": None, "module": "errores", "action": "enviar", "entity": "carga"})
    )
    file_id = DatabaseFileStorage().save("original.xlsx", b"contenido", "application/x")
    OutboxAttachment.objects.create(email=email, file_id=file_id, name="Errores.xlsx")
    sender, audit = FakeSender(), FakeAudit()

    dispatcher_for(FakeSender(fail=True), 3, audit).dispatch_pending()
    assert audit.entries == []

    dispatcher_for(sender, 3, audit).dispatch_pending()
    assert sender.sent[0].attachments == [("Errores.xlsx", b"contenido")]
    assert audit.entries == [AuditEntry(None, "errores", "enviar", "carga")]


@pytest.mark.django_db
def test_missing_attachment_is_a_failed_attempt():
    email = pending()
    OutboxAttachment.objects.create(email=email, file_id=999, name="Errores.xlsx")
    assert dispatcher_for(FakeSender(), 1).dispatch_pending() == 0
    email.refresh_from_db()
    assert email.status == OutboxEmail.Status.FAILED
