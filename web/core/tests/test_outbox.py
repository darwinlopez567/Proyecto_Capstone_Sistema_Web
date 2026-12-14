import pytest
from django.core import mail

from core.infrastructure import SmtpEmailSender
from core.interfaces import EmailSender
from core.models import OutboxEmail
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


def pending(**fields):
    data = {"to": "a@pronaca.com, b@pronaca.com", "subject": "Asunto", "body": "Texto"}
    return OutboxEmail.objects.create(**{**data, **fields})


@pytest.mark.django_db
def test_sends_pending_and_marks_as_sent():
    email = pending()
    sender = FakeSender()

    assert OutboxDispatcher(sender, max_attempts=3).dispatch_pending() == 1

    email.refresh_from_db()
    assert email.status == OutboxEmail.Status.SENT
    assert email.sent_at is not None
    assert sender.sent[0].to == ["a@pronaca.com", "b@pronaca.com"]


@pytest.mark.django_db
def test_failed_email_stays_pending_until_max_attempts():
    email = pending()
    dispatcher = OutboxDispatcher(FakeSender(fail=True), max_attempts=2)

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
    assert OutboxDispatcher(FakeSender(), max_attempts=3).dispatch_pending() == 0


@pytest.mark.django_db
def test_smtp_sender_uses_django_mail(settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
    pending(html_body="<p>Texto</p>")
    OutboxDispatcher(SmtpEmailSender(), max_attempts=3).dispatch_pending()
    assert mail.outbox[0].alternatives[0].content == "<p>Texto</p>"


@pytest.mark.django_db
def test_parameter_uses_default_when_table_is_missing():
    assert get_int_parameter("intentos_envio_correo", 7) == 7
