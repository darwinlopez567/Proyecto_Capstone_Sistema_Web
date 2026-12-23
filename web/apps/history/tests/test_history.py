from datetime import date

import pytest
from django.urls import reverse

from apps.audit.models import AuditLog
from apps.uploads.models import Load
from core.infrastructure import DatabaseFileStorage
from core.models import Category, Plant
from core.modules import Module
from core.permissions import Role

pytestmark = pytest.mark.django_db
INDEX = reverse("history:index")
CONTENT = b"contenido original del excel"


@pytest.fixture
def catalog():
    return {
        "puembo": Plant.objects.create(name="ABA Puembo"),
        "pifo": Plant.objects.create(name="Congelados Pifo"),
        "antibiotics": Category.objects.create(name="Antibióticos"),
        "water": Category.objects.create(name="Agua"),
    }


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def analyst(make_user, catalog):
    user = make_user("planta@pronaca.com", plants=[catalog["puembo"]])
    user.categories.set([catalog["antibiotics"]])
    return user


@pytest.fixture
def make_load(catalog, analyst):
    def make(plant="puembo", category="antibiotics", name="Datos.xlsx", file_id=None, **fields):
        file_id = file_id or DatabaseFileStorage().save(name, CONTENT, "application/vnd.ms-excel")
        defaults = {
            "user_id": analyst.pk,
            "period_start": date(2026, 12, 7),
            "period_end": date(2026, 12, 13),
            "status": Load.Status.VALID,
            "is_current": True,
        }
        return Load.objects.create(
            plant_id=catalog[plant].pk,
            category_id=catalog[category].pk,
            original_file_id=file_id,
            **defaults | fields,
        )

    return make


def download(client, load):
    return client.get(reverse("history:download", args=[load.pk]))


def shown(response):
    return {row.load.pk: row for row in response.context["rows"]}


@pytest.mark.parametrize(
    ("status", "is_current", "expected"),
    [
        ("VALIDADA", True, "Vigente"),
        ("CON_ERRORES", True, "Vigente"),
        ("VALIDADA", False, "Reemplazada"),
        ("PENDIENTE", False, "En espera"),
        ("PROCESANDO", False, "En espera"),
        ("FALLIDA", True, "Sin efecto"),
        ("NO_EJECUTADA", False, "Sin efecto"),
    ],
)
def test_each_load_shows_if_it_is_current_or_replaced(client, admin, make_load, status, is_current, expected):
    load = make_load(status=status, is_current=is_current)
    client.force_login(admin)
    assert shown(client.get(INDEX))[load.pk].validity[0] == expected


def test_plant_missing_in_the_file_is_shown_without_data(client, admin, make_load):
    saved = make_load()
    missing = make_load(plant="pifo", file_id=saved.original_file_id, status="NO_EJECUTADA", total_rows=0)
    rejected = make_load(status="NO_EJECUTADA", total_rows=0)
    client.force_login(admin)
    rows = shown(client.get(INDEX))
    assert rows[missing.pk].validity == ("Sin datos", "gray")
    assert rows[rejected.pk].validity == ("Sin efecto", "red")


def test_original_is_downloaded_as_uploaded_and_audited(client, analyst, make_load):
    load = make_load(name="Antibióticos Ñ.xlsx", is_current=False)
    client.force_login(analyst)
    response = download(client, load)
    assert b"".join(response.streaming_content) == CONTENT
    assert "attachment" in response["Content-Disposition"]
    entry = AuditLog.objects.get(action="descargar_original")
    assert (entry.user_id, entry.entity_id, entry.new_value) == (
        analyst.pk,
        str(load.pk),
        "Antibióticos Ñ.xlsx",
    )


def test_plant_user_only_sees_own_plants_and_categories(client, analyst, make_load):
    own, other_plant, other_category = make_load(), make_load(plant="pifo"), make_load(category="water")
    client.force_login(analyst)
    response = client.get(INDEX)
    assert set(shown(response)) == {own.pk}
    assert set(response.context["form"].fields["plant"].queryset) == set(analyst.plants.all())
    for load in (other_plant, other_category):
        assert download(client, load).status_code == 404


def test_file_shared_with_another_plant_is_not_downloaded(client, analyst, admin, make_load):
    own = make_load()
    make_load(plant="pifo", file_id=own.original_file_id)
    client.force_login(analyst)
    response = client.get(INDEX)
    assert "No disponible" in response.text
    assert download(client, own).status_code == 404
    client.force_login(admin)
    assert download(client, own).status_code == 200


def test_file_uploaded_by_an_admin_is_only_for_the_admin(client, analyst, admin, make_load):
    load = make_load(user_id=admin.pk)
    client.force_login(analyst)
    assert load.pk in shown(client.get(INDEX))
    assert download(client, load).status_code == 404
    client.force_login(admin)
    assert download(client, load).status_code == 200


def test_filters(client, admin, catalog, make_load):
    current = make_load(name="Puembo.xlsx")
    replaced = make_load(name="Pifo.xlsx", plant="pifo", is_current=False)
    client.force_login(admin)
    for params, expected in [
        ({"text": "puem"}, {current.pk}),
        ({"plant": catalog["pifo"].pk}, {replaced.pk}),
        ({"category": catalog["water"].pk}, set()),
        ({"validity": "vigente"}, {current.pk}),
        ({"validity": "reemplazada"}, {replaced.pk}),
        ({"date_from": "2099-01-01"}, set()),
        ({"date_to": "2099-01-01"}, {current.pk, replaced.pk}),
    ]:
        assert set(shown(client.get(INDEX, params))) == expected, params
    response = client.get(INDEX, {"date_from": "2026-12-10", "date_to": "2026-12-01"})
    assert "anterior a la inicial" in response.text


def test_pagination_keeps_filters(client, admin, make_load):
    file_id = make_load().original_file_id
    for _ in range(20):
        make_load(file_id=file_id)
    client.force_login(admin)
    response = client.get(INDEX, {"validity": "vigente"})
    assert len(response.context["rows"]) == 20
    assert "validity=vigente&pagina=2" in response.text


def test_load_without_file_and_historic_load_are_listed(client, admin, make_load):
    load = make_load(is_historic=True, period_start=None, period_end=None, total_rows=10, valid_rows=8)
    Load.objects.filter(pk=load.pk).update(original_file_id=None)
    client.force_login(admin)
    response = client.get(INDEX)
    assert "Todo el archivo (histórico)" in response.text and "8 / 10" in response.text
    assert download(client, load).status_code == 404


def test_module_permission_is_required(client, make_user, make_load):
    load = make_load()
    manager = make_user("gerente@pronaca.com", Role.GENERAL_MANAGER)
    client.force_login(manager)
    assert client.get(INDEX).status_code == 403
    assert download(client, load).status_code == 403
    manager.module_permissions.create(module=Module.HISTORY, can_view=True)
    assert client.get(INDEX).status_code == 200
