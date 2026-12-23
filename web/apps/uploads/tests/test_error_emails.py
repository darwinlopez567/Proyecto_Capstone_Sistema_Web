import json
from datetime import timedelta

import pytest
from django.core import mail
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.uploads.models import Load
from core.models import OutboxEmail, Plant
from scheduler.jobs import queue_error_files, send_pending_emails

from .conftest import CONTENT

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def mailbox(settings):
    settings.EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"


@pytest.fixture
def overdue():
    return timezone.now() - timedelta(hours=25)


def run():
    queue_error_files()
    send_pending_emails()


def test_overdue_file_is_sent_once_with_its_details(client, owner, make_load, overdue):
    load = make_load(processed_at=overdue)
    run()
    run()
    (email,) = mail.outbox
    assert email.to == [owner.email]
    assert email.attachments[0][:2] == ("Errores_ABA Puembo_2026-12-14_Agua S51.xlsx", CONTENT)
    for text in ("ABA Puembo", "Agua", "14/12/2026 al 20/12/2026", "2 de 10"):
        assert text in email.body and text in email.alternatives[0].content
    entry = AuditLog.objects.get(action="enviar_errores")
    assert (entry.user_id, entry.entity_id) == (None, str(load.pk))
    assert json.loads(entry.new_value)["Destinatario"] == owner.email
    client.force_login(owner)
    assert "Enviado por correo" in client.get(reverse("uploads:errors"), {"follow_up": "enviado"}).text


def test_downloaded_file_is_not_sent(client, owner, make_load, overdue):
    load = make_load(processed_at=overdue)
    client.force_login(owner)
    client.get(reverse("uploads:error_download", args=[load.pk]))
    run()
    assert not mail.outbox


@pytest.mark.parametrize(
    "fields",
    [
        {"processed_at": timezone.now()},
        {"rejected_rows": 0, "status": Load.Status.VALID},
        {"is_current": False},
    ],
    ids=["dentro_del_plazo", "solo_advertencias", "ya_corregido"],
)
def test_files_that_do_not_need_an_email(make_load, overdue, fields):
    make_load(**{"processed_at": overdue} | fields)
    run()
    assert not OutboxEmail.objects.exists()


def test_inactive_user_does_not_receive_emails(owner, make_load, overdue):
    make_load(processed_at=overdue)
    owner.is_active = False
    owner.save()
    run()
    assert not OutboxEmail.objects.exists()


def test_plants_of_the_same_file_go_in_one_email(make_load, overdue):
    first = make_load(processed_at=overdue)
    other = Plant.objects.create(name="ABA Durán")
    make_load(processed_at=overdue, plant_id=other.pk, original_file_id=first.original_file_id)
    run()
    (email,) = mail.outbox
    assert [name for name, *_ in email.attachments] == [
        "Errores_ABA Puembo_2026-12-14_Agua S51.xlsx",
        "Errores_ABA Durán_2026-12-14_Agua S51.xlsx",
    ]


def test_deadline_is_configurable(make_load, overdue, monkeypatch):
    make_load(processed_at=overdue)
    monkeypatch.setattr("scheduler.jobs.error_files.get_int_parameter", lambda key, default: 48)
    run()
    assert not mail.outbox
