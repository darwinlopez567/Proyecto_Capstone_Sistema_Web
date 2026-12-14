import pytest

from conftest import PASSWORD

URL = "/acceso/contrasena/cambiar/"
NEW = "Laboratorio#27"


@pytest.mark.django_db
def test_first_login_blocks_the_system_until_change(client, make_user):
    client.force_login(make_user(must_change_password=True))
    response = client.get("/")
    assert response.status_code == 302
    assert response.url == URL
    assert "Cree su contraseña" in client.get(URL).text


@pytest.mark.django_db
def test_first_login_change_unlocks_the_system(client, make_user):
    user = make_user(must_change_password=True)
    client.force_login(user)
    response = client.post(URL, {"new_password": NEW, "confirm_password": NEW})
    assert response.url == "/"
    user.refresh_from_db()
    assert not user.must_change_password
    assert user.check_password(NEW)
    assert user.password_changed_at is not None
    assert client.get("/").status_code == 200


@pytest.mark.django_db
def test_temporary_password_cannot_be_reused(client, make_user):
    client.force_login(make_user(must_change_password=True))
    response = client.post(URL, {"new_password": PASSWORD, "confirm_password": PASSWORD})
    assert "igual a la anterior" in response.text


@pytest.mark.django_db
def test_confirmation_must_match(client, make_user):
    client.force_login(make_user(must_change_password=True))
    response = client.post(URL, {"new_password": NEW, "confirm_password": "Otra$2027x"})
    assert "no coinciden" in response.text


@pytest.mark.django_db
def test_weak_password_is_rejected(client, make_user):
    client.force_login(make_user(must_change_password=True))
    response = client.post(URL, {"new_password": "debil", "confirm_password": "debil"})
    assert "mayúscula" in response.text


@pytest.mark.django_db
def test_voluntary_change_requires_current_password(client, user):
    client.force_login(user)
    data = {"current_password": "Equivocada1!", "new_password": NEW, "confirm_password": NEW}
    assert "no es correcta" in client.post(URL, data).text
    data["current_password"] = PASSWORD
    assert client.post(URL, data).status_code == 302
    user.refresh_from_db()
    assert user.check_password(NEW)


@pytest.mark.django_db
def test_session_stays_open_after_change(client, user):
    client.force_login(user)
    client.post(URL, {"current_password": PASSWORD, "new_password": NEW, "confirm_password": NEW})
    assert client.get("/").status_code == 200
