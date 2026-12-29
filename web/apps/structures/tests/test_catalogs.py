import json

import pytest
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.uploads.models import Load
from core.models import Business, Category, Line, Plant, PlantCategory
from core.permissions import Role

pytestmark = pytest.mark.django_db


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def plant():
    return Plant.objects.create(name="Aves Bucay")


@pytest.fixture
def category():
    return Category.objects.create(
        name="Antibióticos", kind="CUMPLIMIENTO", frequency="SEMANAL", deadline_day=5
    )


def test_lists_each_catalog(client, admin, plant, category):
    Business.objects.create(name="Consumo Ecuador")
    Line.objects.create(name="Aves")
    client.force_login(admin)
    for kind, name in [
        ("plantas", "Aves Bucay"),
        ("negocios", "Consumo Ecuador"),
        ("categorias", "Antibióticos"),
        ("lineas", "Aves"),
    ]:
        response = client.get(f"/estructuras/catalogos/{kind}/")
        assert response.status_code == 200
        assert name in response.content.decode()


def test_unknown_catalog_returns_404(client, admin):
    client.force_login(admin)
    assert client.get("/estructuras/catalogos/otros/").status_code == 404


def test_plant_user_cannot_manage_catalogs(client, user):
    client.force_login(user)
    assert client.get("/estructuras/catalogos/plantas/").status_code == 403
    assert client.post("/estructuras/catalogos/plantas/nuevo/", {"name": "X"}).status_code == 403


def test_creates_plant_with_categories_and_logs_it(client, admin, category):
    client.force_login(admin)
    response = client.post(
        "/estructuras/catalogos/plantas/nuevo/", {"name": "  Aves   Yaruquí ", "categories": [category.pk]}
    )
    assert response.status_code == 302
    plant = Plant.objects.get(name="Aves Yaruquí")
    assert PlantCategory.objects.filter(plant=plant, category=category).exists()
    entry = AuditLog.objects.get(action="crear_catalogo")
    assert entry.entity == "planta"
    assert json.loads(entry.new_value)["Categorías"] == "Antibióticos"


def test_rejects_duplicated_name_ignoring_case(client, admin, plant):
    client.force_login(admin)
    response = client.post("/estructuras/catalogos/plantas/nuevo/", {"name": "aves bucay"})
    assert response.status_code == 200
    assert "Ya existe una planta con este nombre" in response.content.decode()


def test_editing_category_keeps_its_delivery_rule(client, admin, category):
    client.force_login(admin)
    url = f"/estructuras/catalogos/categorias/{category.pk}/editar/"
    client.post(url, {"name": "Antibióticos aves", "kind": "INDICADOR"})
    category.refresh_from_db()
    assert (category.name, category.kind) == ("Antibióticos aves", "INDICADOR")
    assert (category.frequency, category.deadline_day) == ("SEMANAL", 5)
    listing = client.get("/estructuras/catalogos/categorias/").content.decode()
    assert "Semanal, hasta el viernes de la semana siguiente" in listing


def test_editing_plant_keeps_its_delivery_exceptions(client, admin, plant, category):
    other = Category.objects.create(name="Micotoxinas")
    PlantCategory.objects.create(plant=plant, category=category, frequency="MENSUAL", month_day=10)
    client.force_login(admin)
    url = f"/estructuras/catalogos/plantas/{plant.pk}/editar/"
    client.post(url, {"name": "Aves Bucay", "categories": [category.pk, other.pk]})
    links = PlantCategory.objects.filter(plant=plant).order_by("category_id")
    assert list(links.values_list("category_id", "frequency", "month_day")) == [
        (category.pk, "MENSUAL", 10),
        (other.pk, None, None),
    ]
    client.post(url, {"name": "Aves Bucay", "categories": [other.pk]})
    assert [link.category_id for link in PlantCategory.objects.filter(plant=plant)] == [other.pk]


def test_deactivating_unused_business_is_direct(client, admin):
    business = Business.objects.create(name="Internacionales")
    client.force_login(admin)
    client.post(f"/estructuras/catalogos/negocios/{business.pk}/estado/", {"active": "0"})
    business.refresh_from_db()
    assert not business.is_active
    assert AuditLog.objects.filter(action="desactivar_catalogo", entity="negocio").exists()


def test_deactivating_plant_in_use_asks_for_confirmation(client, admin, make_user, plant, category):
    make_user("planta@pronaca.com", plants=[plant])
    Load.objects.create(
        plant_id=plant.pk,
        category_id=category.pk,
        period_start="2026-12-07",
        period_end="2026-12-13",
        user_id=admin.pk,
        status="VALIDADA",
        created_at=timezone.now(),
    )
    client.force_login(admin)
    url = f"/estructuras/catalogos/plantas/{plant.pk}/estado/"
    response = client.post(url, {"active": "0"})
    content = response.content.decode()
    assert "1 usuarios activos" in content
    assert "1 cargas registradas" in content
    plant.refresh_from_db()
    assert plant.is_active

    client.post(url, {"active": "0", "confirmed": "1"})
    plant.refresh_from_db()
    assert not plant.is_active
    assert Load.objects.filter(plant_id=plant.pk).exists()


def test_inactive_plant_is_not_offered_in_forms(admin, plant):
    from core.repositories import CatalogRepository

    plant.is_active = False
    plant.save()
    assert plant not in CatalogRepository().active_plants()


def test_catalogs_live_inside_structures_menu_option(client, admin):
    client.force_login(admin)
    response = client.get("/estructuras/catalogos/plantas/")
    active = [
        item["label"] for section in response.context["menu"] for item in section["items"] if item["active"]
    ]
    assert active == ["Estructuras"]
