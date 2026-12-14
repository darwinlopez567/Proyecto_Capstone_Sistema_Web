import pytest

from apps.access.models import UnlockRequest
from apps.access.services.factory import unlock_service
from conftest import PASSWORD
from core.models import OutboxEmail
from core.permissions import Role

LOCKED = "/acceso/cuenta-bloqueada/"


def lock_account(client):
    for _ in range(3):
        response = client.post("/acceso/ingresar/", {"email": "analista@pronaca.com", "password": "mala"})
    return response


@pytest.mark.django_db
def test_third_failure_shows_locked_page(client, user):
    response = lock_account(client)
    assert response.url == LOCKED
    assert "Se superó el límite de intentos" in client.get(LOCKED).text


@pytest.mark.django_db
def test_request_reaches_the_administrators(client, user, make_user):
    make_user("admin@pronaca.com", role=Role.ADMIN)
    lock_account(client)
    client.post(LOCKED, {"reason": "Olvidé mi contraseña"})
    request = UnlockRequest.objects.get()
    assert request.reason == "Olvidé mi contraseña"
    email = OutboxEmail.objects.get()
    assert email.to == "admin@pronaca.com"
    assert "analista@pronaca.com" in email.body
    assert "Solicitud enviada" in client.get(LOCKED).text


@pytest.mark.django_db
def test_duplicate_requests_are_not_created(client, user):
    lock_account(client)
    client.post(LOCKED, {"reason": ""})
    client.post(LOCKED, {"reason": "otra vez"})
    assert UnlockRequest.objects.count() == 1


@pytest.mark.django_db
def test_locked_page_requires_a_locked_account(client, user):
    assert client.get(LOCKED).url == "/acceso/ingresar/"


@pytest.mark.django_db
def test_unlock_restores_access(client, user, make_user):
    admin = make_user("admin@pronaca.com", role=Role.ADMIN)
    lock_account(client)
    client.post(LOCKED, {"reason": ""})
    unlock_service().unlock(user, admin)
    user.refresh_from_db()
    assert not user.is_locked
    assert user.failed_login_attempts == 0
    assert UnlockRequest.objects.get().status == UnlockRequest.Status.ATTENDED
    response = client.post("/acceso/ingresar/", {"email": user.email, "password": PASSWORD})
    assert response.url == "/"
