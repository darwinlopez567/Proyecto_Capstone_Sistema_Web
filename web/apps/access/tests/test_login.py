import pytest
from django.urls import reverse

from conftest import PASSWORD

LOGIN = "/acceso/ingresar/"


def post_login(client, email="analista@pronaca.com", password=PASSWORD, **extra):
    return client.post(LOGIN, {"email": email, "password": password, **extra})


@pytest.mark.django_db
def test_login_page_renders(client):
    response = client.get(LOGIN)
    assert response.status_code == 200
    assert "Iniciar sesión" in response.text


@pytest.mark.django_db
def test_valid_credentials_open_session(client, user):
    response = post_login(client, email="ANALISTA@pronaca.com")
    assert response.status_code == 302
    assert response.url == reverse("home")
    user.refresh_from_db()
    assert user.last_login is not None


@pytest.mark.django_db
def test_wrong_password_shows_remaining_attempts(client, user):
    response = post_login(client, password="incorrecta")
    assert "Correo o contraseña incorrectos" in response.text
    assert "Le quedan 2 intentos" in response.text


@pytest.mark.django_db
def test_unknown_email_shows_generic_error(client):
    response = post_login(client, email="nadie@pronaca.com")
    assert "Correo o contraseña incorrectos" in response.text
    assert "intentos" not in response.text


@pytest.mark.django_db
def test_account_locks_after_max_attempts(client, user):
    for _ in range(3):
        post_login(client, password="incorrecta")
    user.refresh_from_db()
    assert user.is_locked
    response = post_login(client)
    assert response.url == "/acceso/cuenta-bloqueada/"
    assert "_auth_user_id" not in client.session


@pytest.mark.django_db
def test_success_resets_failed_attempts(client, user):
    post_login(client, password="incorrecta")
    post_login(client)
    user.refresh_from_db()
    assert user.failed_login_attempts == 0


@pytest.mark.django_db
def test_inactive_user_cannot_login(client, make_user):
    make_user(is_active=False)
    assert post_login(client).status_code == 200


@pytest.mark.django_db
def test_redirects_to_safe_next_only(client, user):
    assert post_login(client, next="/salud/").url == "/salud/"
    client.logout()
    assert post_login(client, next="https://otro-sitio.com/").url == reverse("home")


@pytest.mark.django_db
def test_pages_require_authentication(client):
    response = client.get("/")
    assert response.status_code == 302
    assert response.url.startswith(LOGIN)


@pytest.mark.django_db
def test_logout_requires_post(client, user):
    client.force_login(user)
    assert client.get("/acceso/salir/").status_code == 405
    response = client.post("/acceso/salir/")
    assert response.url == LOGIN
    assert client.get("/").status_code == 302


@pytest.mark.django_db
def test_login_form_has_csrf_and_hidden_password(client):
    response = client.get(LOGIN)
    assert "csrfmiddlewaretoken" in response.text
    assert 'type="password"' in response.text
