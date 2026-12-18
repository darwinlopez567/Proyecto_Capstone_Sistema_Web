import json

import pytest

from apps.access.validators import PasswordComplexityValidator
from apps.audit.models import AuditLog
from apps.users.models import User
from apps.users.services import generate_temporary_password
from core.models import Category, OutboxEmail, Plant, PlantCategory
from core.permissions import Role

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def catalog():
    yaruqui = Plant.objects.create(name="Yaruquí")
    other = Plant.objects.create(name="Santo Domingo")
    micro = Category.objects.create(name="Microbiología")
    metals = Category.objects.create(name="Metales")
    PlantCategory.objects.create(plant=yaruqui, category=micro)
    PlantCategory.objects.create(plant=other, category=metals)
    return {"plant": yaruqui, "other": other, "micro": micro, "metals": metals}


def account(role=Role.PLANT_USER, email="msilva@pronaca.com"):
    return {"first_name": "María", "last_name": "Silva", "email": email, "role": role}


def test_temporary_password_meets_the_rules():
    for _ in range(20):
        PasswordComplexityValidator().validate(generate_temporary_password())


def test_only_admin_can_register_users(client, user):
    client.force_login(user)
    assert client.get("/usuarios/").status_code == 403
    assert client.get("/usuarios/nuevo/").status_code == 403


def test_email_cannot_be_repeated(client, admin, user):
    client.force_login(admin)
    response = client.post("/usuarios/nuevo/", account(email=user.email.upper()))
    assert "Ya existe un usuario con este correo" in response.text


def test_plant_user_needs_plant_and_category(client, admin, catalog):
    client.force_login(admin)
    client.post("/usuarios/nuevo/", account())
    response = client.post("/usuarios/nuevo/alcance/", {})
    assert "Seleccione al menos una planta" in response.text
    response = client.post("/usuarios/nuevo/alcance/", {"plants": [catalog["plant"].pk]})
    assert "Seleccione al menos una categoría" in response.text


def test_category_must_belong_to_the_plant(client, admin, catalog):
    client.force_login(admin)
    client.post("/usuarios/nuevo/", account())
    data = {"plants": [catalog["plant"].pk], "categories": [catalog["metals"].pk]}
    response = client.post("/usuarios/nuevo/alcance/", data)
    assert "no entrega ninguna de las plantas" in response.text


def test_register_creates_user_sends_email_and_logs(client, admin, catalog):
    client.force_login(admin)
    client.post("/usuarios/nuevo/", account())
    data = {"plants": [catalog["plant"].pk], "categories": [catalog["micro"].pk]}
    response = client.post("/usuarios/nuevo/alcance/", data, follow=True)
    user = User.objects.get(email="msilva@pronaca.com")
    assert user.must_change_password and list(user.plants.all()) == [catalog["plant"]]
    assert list(user.categories.all()) == [catalog["micro"]]
    email = OutboxEmail.objects.get()
    assert email.to == user.email
    password = email.body.split("Contraseña temporal: ")[1].split()[0]
    assert user.check_password(password)
    entry = AuditLog.objects.get(action="crear_usuario")
    assert entry.user_id == admin.pk
    assert json.loads(entry.new_value)["Plantas"] == "Yaruquí"
    assert "Se creó el usuario msilva@pronaca.com" in response.text


def test_general_manager_has_no_plant(client, admin, catalog):
    client.force_login(admin)
    client.post("/usuarios/nuevo/", account(role=Role.GENERAL_MANAGER))
    client.post("/usuarios/nuevo/alcance/", {"plants": [catalog["plant"].pk]})
    user = User.objects.get(email="msilva@pronaca.com")
    assert not user.plants.exists()
    assert not user.categories.exists()


def test_new_user_must_change_password_on_first_login(client, admin, catalog):
    client.force_login(admin)
    client.post("/usuarios/nuevo/", account(role=Role.GENERAL_MANAGER))
    client.post("/usuarios/nuevo/alcance/", {})
    password = OutboxEmail.objects.get().body.split("Contraseña temporal: ")[1].split()[0]
    client.logout()
    response = client.post("/acceso/ingresar/", {"email": "msilva@pronaca.com", "password": password})
    assert response.status_code == 302
    assert client.get("/").status_code == 302


def test_list_shows_users_with_status_and_filters(client, admin, user):
    client.force_login(admin)
    response = client.get("/usuarios/")
    assert user.email in response.text and "Activo" in response.text
    response = client.get("/usuarios/", {"role": Role.ADMIN})
    assert user.email not in response.text


def test_user_can_work_with_several_plants(client, admin, catalog):
    client.force_login(admin)
    client.post("/usuarios/nuevo/", account())
    plants = [catalog["plant"].pk, catalog["other"].pk]
    data = {"plants": plants, "categories": [catalog["micro"].pk, catalog["metals"].pk]}
    client.post("/usuarios/nuevo/alcance/", data)
    user = User.objects.get(email="msilva@pronaca.com")
    assert user.allowed_plant_ids() == set(plants)
    assert user.can_access_category(catalog["other"].pk, catalog["metals"].pk)
    entry = AuditLog.objects.get(action="crear_usuario")
    assert json.loads(entry.new_value)["Plantas"] == "Santo Domingo, Yaruquí"
