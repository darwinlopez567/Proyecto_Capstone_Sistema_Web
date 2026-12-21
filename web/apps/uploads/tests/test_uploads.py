import io
import json
from datetime import date, timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from openpyxl import Workbook

from apps.audit.models import AuditLog
from apps.structures.models import StructureVersion
from apps.uploads.models import Load
from apps.uploads.services import period_options
from core.models import Category, FileRecord, Plant, PlantCategory
from core.module_permissions import Action
from core.modules import Module
from core.permissions import Role

pytestmark = pytest.mark.django_db
CREATE = reverse("uploads:create")


def excel(name="Antibioticos.xlsx"):
    buffer = io.BytesIO()
    book = Workbook()
    book.active.append(["PLANTA", "F. INGRESO"])
    book.save(buffer)
    return SimpleUploadedFile(name, buffer.getvalue())


@pytest.fixture
def catalog():
    """Dos plantas; Antibióticos la entregan ambas y Agua solo Puembo, sin estructura publicada."""
    puembo, pifo = Plant.objects.create(name="ABA Puembo"), Plant.objects.create(name="Congelados Pifo")
    antibiotics = Category.objects.create(name="Antibióticos", frequency="SEMANAL")
    water = Category.objects.create(name="Agua", frequency="MENSUAL")
    for plant, category in [(puembo, antibiotics), (pifo, antibiotics), (puembo, water)]:
        PlantCategory.objects.create(plant=plant, category=category)
    StructureVersion.objects.create(category=antibiotics, number=1, is_current=True)
    return {"puembo": puembo, "pifo": pifo, "antibiotics": antibiotics, "water": water}


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def analyst(make_user, catalog):
    user = make_user("planta@pronaca.com", plants=[catalog["puembo"]])
    user.categories.set([catalog["antibiotics"], catalog["water"]])
    return user


def payload(catalog, **changes):
    data = {
        "category": catalog["antibiotics"].pk,
        "mode": "rango",
        "start": "2026-12-07",
        "end": "2026-12-13",
        "file": excel(),
    }
    data.update(changes)
    return {key: value for key, value in data.items() if value is not None}


def test_plant_user_registers_a_pending_load(client, analyst, catalog):
    client.force_login(analyst)
    file = excel()
    content = file.read()
    file.seek(0)
    response = client.post(CREATE, payload(catalog, file=file))

    load = Load.objects.get()
    assert response.url == reverse("uploads:pending", args=[load.original_file_id])
    assert (load.plant_id, load.category_id, load.user_id) == (
        catalog["puembo"].pk,
        catalog["antibiotics"].pk,
        analyst.pk,
    )
    assert (load.status, load.is_current, load.is_historic) == ("PENDIENTE", False, False)
    assert (load.period_start, load.period_end) == (date(2026, 12, 7), date(2026, 12, 13))
    record = FileRecord.objects.get(pk=load.original_file_id)
    assert (record.name, bytes(record.content)) == ("Antibioticos.xlsx", content)
    entry = AuditLog.objects.get(action="registrar_carga")
    assert json.loads(entry.new_value)["Datos a ejecutar"] == "07/12/2026 al 13/12/2026"


def test_user_with_two_plants_registers_the_file_for_both(client, analyst, catalog):
    analyst.plants.add(catalog["pifo"])
    client.force_login(analyst)
    client.post(CREATE, payload(catalog))
    loads = Load.objects.all()
    assert {load.plant_id for load in loads} == {catalog["puembo"].pk, catalog["pifo"].pk}
    assert len({load.original_file_id for load in loads}) == 1
    assert FileRecord.objects.count() == 1


def test_form_only_offers_the_user_categories(client, analyst, catalog):
    other = Category.objects.create(name="Micotoxinas")
    PlantCategory.objects.create(plant=catalog["puembo"], category=other)
    client.force_login(analyst)
    form = client.get(CREATE).context["form"]
    assert "plant" not in form.fields
    assert set(form.fields["category"].queryset) == {catalog["antibiotics"], catalog["water"]}
    client.post(CREATE, payload(catalog, category=other.pk))
    assert not Load.objects.exists()


def test_category_without_structure_is_rejected(client, analyst, catalog):
    client.force_login(analyst)
    response = client.post(CREATE, payload(catalog, category=catalog["water"].pk))
    assert "no tiene una estructura publicada" in response.context["form"].errors["category"][0]


def test_admin_loads_the_whole_file_without_dates(client, admin, catalog):
    client.force_login(admin)
    data = payload(catalog, plant=catalog["pifo"].pk, mode="historico", start=None, end=None)
    response = client.post(CREATE, data, follow=True)
    load = Load.objects.get()
    assert load.is_historic
    assert load.period_start is None and load.period_end is None
    assert "Todo el archivo (histórico)" in response.text


def test_plant_user_cannot_load_the_whole_file(client, analyst, catalog):
    client.force_login(analyst)
    assert "Todo el archivo" not in client.get(CREATE).text
    response = client.post(CREATE, payload(catalog, mode="historico", start=None, end=None))
    assert "mode" in response.context["form"].errors
    assert not Load.objects.exists()


def test_admin_must_choose_a_plant_that_delivers_the_category(client, admin, catalog):
    StructureVersion.objects.create(category=catalog["water"], number=1, is_current=True)
    client.force_login(admin)
    assert "plant" in client.post(CREATE, payload(catalog)).context["form"].errors
    data = payload(catalog, plant=catalog["pifo"].pk, category=catalog["water"].pk)
    errors = client.post(CREATE, data).context["form"].errors
    assert "no entrega esta categoría" in errors["category"][0]


@pytest.mark.parametrize(
    ("changes", "field", "message"),
    [
        ({"start": None}, "start", "Escriba la fecha"),
        ({"start": "2026-12-20", "end": "2026-12-13"}, "end", "anterior"),
        ({"file": None}, "file", "Seleccione"),
        ({"file": SimpleUploadedFile("datos.xls", b"x")}, "file", ".xls antiguos"),
        ({"file": SimpleUploadedFile("datos.xlsx", b"no es excel")}, "file", "dañado"),
    ],
)
def test_invalid_data_is_explained(client, analyst, catalog, monkeypatch, changes, field, message):
    monkeypatch.setattr("apps.uploads.forms.upload.timezone.localdate", lambda: date(2026, 12, 21))
    client.force_login(analyst)
    response = client.post(CREATE, payload(catalog, **changes))
    assert message in response.context["form"].errors[field][0]
    assert not FileRecord.objects.exists()


def test_future_start_and_big_file_are_rejected(client, analyst, catalog, monkeypatch):
    monkeypatch.setattr("apps.uploads.forms.upload.get_int_parameter", lambda key, default: 0)
    client.force_login(analyst)
    future = (date.today() + timedelta(days=5)).isoformat()
    errors = client.post(CREATE, payload(catalog, start=future, end=future)).context["form"].errors
    assert "futura" in errors["start"][0]
    assert "supera los 0 MB" in errors["file"][0]


def test_pending_load_is_private_and_can_be_discarded(client, analyst, admin, catalog):
    client.force_login(analyst)
    client.post(CREATE, payload(catalog))
    file_id = Load.objects.get().original_file_id
    assert "Antibioticos.xlsx" in client.get(reverse("uploads:index")).text

    client.force_login(admin)
    assert client.post(reverse("uploads:discard", args=[file_id])).status_code == 404

    client.force_login(analyst)
    client.post(reverse("uploads:discard", args=[file_id]))
    assert not Load.objects.exists() and not FileRecord.objects.exists()
    assert AuditLog.objects.filter(action="descartar_carga").exists()


def test_processed_load_cannot_be_discarded(client, analyst, catalog):
    client.force_login(analyst)
    client.post(CREATE, payload(catalog))
    Load.objects.update(status=Load.Status.VALID)
    file_id = Load.objects.get().original_file_id
    assert client.post(reverse("uploads:discard", args=[file_id])).status_code == 404
    assert Load.objects.exists()


def test_view_permission_is_not_enough_to_upload(client, analyst):
    analyst.module_permissions.create(module=Module.UPLOADS, can_view=True)
    client.force_login(analyst)
    assert not analyst.has_module_permission(Module.UPLOADS, Action.EXECUTE)
    assert "Nueva carga" not in client.get(reverse("uploads:index")).text
    assert client.get(CREATE).status_code == 403


def test_general_manager_has_no_access(client, make_user):
    client.force_login(make_user("gerente@pronaca.com", Role.GENERAL_MANAGER))
    assert client.get(reverse("uploads:index")).status_code == 403


def test_period_options_cover_weeks_and_months():
    options = period_options(date(2027, 1, 5))
    assert options["SEMANAL"][0]["start"] == "2027-01-04"
    assert options["SEMANAL"][1] == {
        "label": "Semana 53 · 28/12/2026 al 03/01/2027",
        "start": "2026-12-28",
        "end": "2027-01-03",
    }
    assert options["MENSUAL"][1] == {
        "label": "Diciembre 2026",
        "start": "2026-12-01",
        "end": "2026-12-31",
    }
    assert options["EVENTUAL"] == []
