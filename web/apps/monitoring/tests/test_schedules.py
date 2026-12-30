import json

import pytest
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.structures.models import StructureVersion
from core.delivery_rules import DeliveryRule
from core.models import Category, Plant, PlantCategory
from core.permissions import Role
from core.repositories import CatalogRepository

pytestmark = pytest.mark.django_db
LIST = reverse("monitoring:schedules")


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def category():
    return Category.objects.create(name="Físico-químico", frequency="SEMANAL", deadline_day=5)


@pytest.fixture
def plants(category):
    names = ("ABA Tambillo", "Aves Bucay", "Aves Yaruquí")
    plants = [Plant.objects.create(name=name) for name in names]
    for plant in plants:
        PlantCategory.objects.create(plant=plant, category=category)
    return plants


def edit_url(category):
    return reverse("monitoring:schedule_edit", args=[category.pk])


def payload(plants, *choices, **changes):
    """Regla general semanal y una opción por planta; por defecto todas siguen la general."""
    data = {"general-frequency": "SEMANAL", "general-weekday": 5, "general-week": "siguiente"}
    for plant, choice in zip(plants, choices or ["GENERAL"] * len(plants), strict=True):
        data[f"planta-{plant.pk}-frequency"] = choice
    return data | changes


def rules(category):
    return {pk: items.get(category.pk) for pk, items in CatalogRepository().delivery_rules().items()}


def test_general_rule_with_exceptions_per_plant(client, admin, category, plants):
    client.force_login(admin)
    tambillo, bucay, yaruqui = plants
    data = payload(
        plants,
        "GENERAL",
        "MENSUAL",
        "NO_APLICA",
        **{"general-weekday": 3, "general-week": "misma", f"planta-{bucay.pk}-month_day": 10},
    )
    assert client.post(edit_url(category), data).url == LIST
    assert rules(category) == {
        tambillo.pk: DeliveryRule("SEMANAL", 3, True),
        bucay.pk: DeliveryRule("MENSUAL", month_day=10),
    }
    frequencies = CatalogRepository().frequencies_by_plant()
    assert frequencies == {tambillo.pk: {category.pk: "SEMANAL"}, bucay.pk: {category.pk: "MENSUAL"}}

    page = client.get(LIST).content.decode()
    assert "Hasta el miércoles de la misma semana" in page and "Aves Bucay" in page
    form = client.get(edit_url(category)).context["form"]
    assert [row["frequency"].value() for row in form.plants] == ["GENERAL", "MENSUAL", "NO_APLICA"]


def test_changes_are_logged_and_can_be_reverted(client, admin, category, plants):
    client.force_login(admin)
    client.post(edit_url(category), payload(plants, "GENERAL", "EVENTUAL", "NO_APLICA"))
    entry = AuditLog.objects.get(action="configurar_entregas")
    assert json.loads(entry.old_value) == {"Aves Bucay": "Regla general", "Aves Yaruquí": "Regla general"}
    assert json.loads(entry.new_value) == {
        "Categoría": "Físico-químico",
        "Aves Bucay": "Cuando haya datos",
        "Aves Yaruquí": "No aplica",
    }
    client.post(reverse("audit:revert", args=[entry.pk]), {"motivo": "Eran las plantas equivocadas"})
    assert rules(category) == {plant.pk: DeliveryRule("SEMANAL", 5) for plant in plants}


def test_saving_without_changes_is_not_logged(client, admin, category, plants):
    client.force_login(admin)
    response = client.post(edit_url(category), payload(plants), follow=True)
    assert "No había cambios por guardar." in response.content.decode()
    assert not AuditLog.objects.filter(action="configurar_entregas").exists()


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"general-weekday": ""}, "Elija el día límite."),
        ({"general-frequency": "MENSUAL"}, "Escriba el día límite."),
        ({"general-frequency": "MENSUAL", "general-month_day": "32"}, "Escriba un día del 1 al 31."),
        ({"general-frequency": "OTRA"}, "Revise los campos marcados."),
    ],
)
def test_invalid_rule_saves_nothing(client, admin, category, plants, changes, message):
    client.force_login(admin)
    response = client.post(edit_url(category), payload(plants, "GENERAL", "GENERAL", "NO_APLICA", **changes))
    assert message in response.content.decode()
    assert len(rules(category)) == 3


def test_inactive_plants_keep_their_rule(client, admin, category, plants):
    Plant.objects.filter(pk=plants[0].pk).update(is_active=False)
    client.force_login(admin)
    client.post(edit_url(category), payload(plants[1:], "NO_APLICA", "GENERAL"))
    assert set(rules(category)) == {plants[0].pk, plants[2].pk}


@pytest.mark.parametrize("role", [Role.PLANT_USER, Role.PLANT_MANAGER, Role.GENERAL_MANAGER])
def test_only_who_configures_monitoring_can_enter(client, make_user, category, role):
    client.force_login(make_user("otro@pronaca.com", role))
    assert client.get(LIST).status_code == 403
    assert client.post(edit_url(category), {}).status_code == 403
    assert "Calendario de entregas" not in client.get("/").content.decode()


def test_upload_form_follows_each_plant_rule(client, admin, category, plants):
    StructureVersion.objects.create(category=category, number=1, is_current=True)
    client.force_login(admin)
    client.post(edit_url(category), payload(plants, "GENERAL", "EVENTUAL", "NO_APLICA"))
    data = client.get(reverse("uploads:create")).context["form_data"]
    assert [data["frequencies"][plant.pk] for plant in plants] == [
        {category.pk: "SEMANAL"},
        {category.pk: "EVENTUAL"},
        {},
    ]
    declarable = client.get(reverse("uploads:no_data_create")).context["form"].frequencies
    assert [declarable[plant.pk] for plant in plants if plant.pk in declarable][:2] == [
        {category.pk: "SEMANAL"},
        {},
    ]
