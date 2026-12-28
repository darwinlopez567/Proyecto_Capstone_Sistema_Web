import re
from datetime import timedelta

import pytest
from django.utils import timezone

from apps.access.models import PasswordResetCode
from core.models import OutboxEmail

START = "/acceso/recuperar/"
CODE = "/acceso/recuperar/codigo/"
NEW = "/acceso/recuperar/nueva/"
NEW_PASSWORD = "Laboratorio#27"


def sent_code():
    return re.search(r"\b(\d{6})\b", OutboxEmail.objects.latest("created_at").body).group(1)


def start(client, email="analista@pronaca.com"):
    return client.post(START, {"email": email})


@pytest.mark.django_db
def test_request_queues_email_with_code(client, user):
    response = start(client)
    assert response.url == CODE
    email = OutboxEmail.objects.get()
    assert email.to == user.email
    assert len(sent_code()) == 6
    assert PasswordResetCode.objects.get().code_hash != sent_code()


@pytest.mark.django_db
def test_unknown_email_gets_same_answer_without_email(client):
    response = start(client, "nadie@pronaca.com")
    assert response.url == CODE
    assert not OutboxEmail.objects.exists()
    assert "n•••e@pronaca.com" in client.get(CODE).text


@pytest.mark.django_db
def test_full_recovery_flow(client, user):
    start(client)
    assert client.post(CODE, {"code": sent_code()}).url == NEW
    response = client.post(NEW, {"new_password": NEW_PASSWORD, "confirm_password": NEW_PASSWORD})
    assert response.url == "/acceso/ingresar/"
    user.refresh_from_db()
    assert user.check_password(NEW_PASSWORD)


@pytest.mark.django_db
def test_code_is_single_use(client, user):
    start(client)
    code = sent_code()
    client.post(CODE, {"code": code})
    assert "no es correcto" in client.post(CODE, {"code": code}).text


@pytest.mark.django_db
def test_expired_code_is_rejected(client, user):
    start(client)
    PasswordResetCode.objects.update(expires_at=timezone.now() - timedelta(seconds=1))
    assert "venció" in client.post(CODE, {"code": sent_code()}).text


@pytest.mark.django_db
def test_wrong_code_counts_attempts_and_cancels_code(client, user):
    start(client)
    code = sent_code()
    wrong = "000000" if code != "000000" else "111111"
    assert "Le quedan 4 intentos" in client.post(CODE, {"code": wrong}).text
    for _ in range(3):
        response = client.post(CODE, {"code": wrong})
    assert "Le queda 1 intento." in response.text
    response = client.post(CODE, {"code": wrong})
    assert "Superó los intentos" in response.text
    assert "no es correcto" in client.post(CODE, {"code": code}).text


@pytest.mark.django_db
def test_resend_waits_before_sending_again(client, user):
    start(client)
    client.post("/acceso/recuperar/reenviar/")
    assert OutboxEmail.objects.count() == 1
    PasswordResetCode.objects.update(created_at=timezone.now() - timedelta(minutes=2))
    client.post("/acceso/recuperar/reenviar/")
    assert OutboxEmail.objects.count() == 2
    assert PasswordResetCode.objects.filter(used_at__isnull=True).count() == 1


@pytest.mark.django_db
def test_new_password_page_requires_verified_code(client, user):
    start(client)
    assert client.get(NEW).url == START


@pytest.mark.django_db
def test_invalid_code_format(client, user):
    start(client)
    assert "6 números" in client.post(CODE, {"code": "12ab"}).text
