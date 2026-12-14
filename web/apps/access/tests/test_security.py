import time

import pytest
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError
from django.test import Client

from apps.access.middleware import SESSION_KEY
from conftest import PASSWORD


@pytest.mark.parametrize(
    ("password", "message"),
    [
        ("Corta1!", "por lo menos 8"),
        ("sinmayuscula1!", "mayúscula"),
        ("SinNumero!!", "número"),
        ("SinSimbolo123", "símbolo"),
    ],
)
def test_password_rules(password, message):
    with pytest.raises(ValidationError) as error:
        validate_password(password)
    assert message in " ".join(error.value.messages)


def test_strong_password_is_accepted():
    validate_password("Calidad#2026")


@pytest.mark.django_db
def test_password_cannot_repeat_current(user):
    with pytest.raises(ValidationError, match="igual a la anterior"):
        validate_password(PASSWORD, user)


@pytest.mark.django_db
def test_password_is_stored_as_hash(user):
    assert user.password != PASSWORD
    assert user.check_password(PASSWORD)


@pytest.mark.django_db
def test_session_closes_after_inactivity(client, user):
    client.force_login(user)
    session = client.session
    session[SESSION_KEY] = int(time.time()) - 16 * 60
    session.save()
    response = client.get("/")
    assert response.status_code == 302
    assert client.get("/").status_code == 302


@pytest.mark.django_db
def test_activity_keeps_session_open(client, user):
    client.force_login(user)
    assert client.get("/").status_code == 200
    assert client.post("/acceso/sesion/mantener/").json() == {"status": "ok"}


@pytest.mark.django_db
def test_login_rejects_post_without_csrf(user):
    client = Client(enforce_csrf_checks=True)
    response = client.post("/acceso/ingresar/", {"email": user.email, "password": PASSWORD})
    assert response.status_code == 403
    assert "formulario" in response.text


def test_session_cookies_are_protected(settings):
    assert settings.SESSION_COOKIE_HTTPONLY
    assert settings.CSRF_COOKIE_HTTPONLY
    assert settings.SESSION_COOKIE_SAMESITE == "Lax"
