import io
import json
from datetime import date

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse
from openpyxl import Workbook

from apps.audit.models import AuditLog
from apps.structures.models import StructureVersion
from apps.uploads.models import Load
from apps.uploads.services import last_allowed_day, period_options, upload_limits
from core.models import Category, FileRecord, Plant, PlantCategory
from core.module_permissions import Action
from core.modules import Module
from core.permissions import Role

pytestmark = [pytest.mark.django_db, pytest.mark.usefixtures("periods_open")]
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


def ranges(*pairs):
    data = {"mode": "rangos", "rangos-0-start": None, "rangos-0-end": None}
    for index, (start, end) in enumerate(pairs):
        data |= {f"rangos-{index}-start": start, f"rangos-{index}-end": end}
    return data


def payload(catalog, **changes):
    data = {
        "category": catalog["antibiotics"].pk,
        "mode": "rango",
        "rangos-TOTAL_FORMS": 3,
        "rangos-INITIAL_FORMS": 0,
        "rangos-0-start": "2026-12-07",
        "rangos-0-end": "2026-12-13",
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


def test_user_with_two_plants_starts_with_both_and_can_leave_one(client, analyst, catalog):
    analyst.plants.add(catalog["pifo"])
    both = [catalog["puembo"].pk, catalog["pifo"].pk]
    client.force_login(analyst)
    assert client.get(CREATE).text.count("checked") >= 2
    assert "plants" in client.post(CREATE, payload(catalog)).context["form"].errors
    client.post(CREATE, payload(catalog, plants=both[:1]))
    assert Load.objects.get().plant_id == both[0]
    Load.objects.all().delete()
    FileRecord.objects.all().delete()

    client.post(CREATE, payload(catalog, plants=both))
    loads = Load.objects.all()
    assert {load.plant_id for load in loads} == {catalog["puembo"].pk, catalog["pifo"].pk}
    assert len({load.original_file_id for load in loads}) == 1
    assert FileRecord.objects.count() == 1


def test_form_only_offers_the_user_categories(client, analyst, catalog):
    other = Category.objects.create(name="Micotoxinas")
    PlantCategory.objects.create(plant=catalog["puembo"], category=other)
    client.force_login(analyst)
    form = client.get(CREATE).context["form"]
    assert "plants" not in form.fields
    assert set(form.fields["category"].queryset) == {catalog["antibiotics"], catalog["water"]}
    client.post(CREATE, payload(catalog, category=other.pk))
    assert not Load.objects.exists()


def test_category_without_structure_is_rejected(client, analyst, catalog):
    client.force_login(analyst)
    response = client.post(CREATE, payload(catalog, category=catalog["water"].pk))
    assert "no tiene una estructura publicada" in response.context["form"].errors["category"][0]


def test_admin_loads_the_whole_file_without_dates(client, admin, catalog):
    client.force_login(admin)
    data = payload(catalog, plants=[catalog["pifo"].pk], mode="historico")
    response = client.post(CREATE, data, follow=True)
    load = Load.objects.get()
    assert load.is_historic
    assert load.period_start is None and load.period_end is None
    assert "Todo el archivo (histórico)" in response.text


def test_plant_user_can_load_the_whole_file_twice_per_category(client, analyst, admin, catalog):
    StructureVersion.objects.create(category=catalog["water"], number=1, is_current=True)
    client.force_login(analyst)
    for _ in range(2):
        client.post(CREATE, payload(catalog, mode="historico"))
    response = client.post(CREATE, payload(catalog, mode="historico"))
    assert "ya usó sus 2 cargas históricas" in response.context["form"].errors["mode"][0]
    assert Load.objects.count() == 2

    client.post(CREATE, payload(catalog, mode="historico", category=catalog["water"].pk))
    client.post(CREATE, payload(catalog))
    assert Load.objects.count() == 4

    client.force_login(admin)
    client.post(CREATE, payload(catalog, plants=[catalog["puembo"].pk], mode="historico"))
    assert Load.objects.count() == 5


def test_failed_discarded_and_admin_loads_do_not_use_an_attempt(client, analyst, admin, catalog):
    key = (catalog["puembo"].pk, catalog["antibiotics"].pk)

    def left():
        return upload_limits(analyst, [catalog["puembo"].pk]).historic_left(*key)

    client.force_login(admin)
    client.post(CREATE, payload(catalog, plants=[catalog["puembo"].pk], mode="historico"))
    client.force_login(analyst)
    assert left() == 2
    client.post(CREATE, payload(catalog, mode="historico"))
    assert left() == 1
    for status, expected in [("VALIDADA", 1), ("CON_ERRORES", 1), ("FALLIDA", 2), ("NO_EJECUTADA", 2)]:
        Load.objects.filter(user_id=analyst.pk).update(status=status)
        assert left() == expected


def test_several_ranges_create_one_load_each(client, analyst, catalog):
    client.force_login(analyst)
    data = payload(catalog, **ranges(("2026-08-01", "2026-10-31"), ("2026-01-01", "2026-03-31")))
    response = client.post(CREATE, data, follow=True)
    periods = Load.objects.order_by("period_start").values_list("period_start", "period_end")
    assert list(periods) == [
        (date(2026, 1, 1), date(2026, 3, 31)),
        (date(2026, 8, 1), date(2026, 10, 31)),
    ]
    assert FileRecord.objects.count() == 1
    assert "01/01/2026 al 31/03/2026, 01/08/2026 al 31/10/2026" in response.text


def test_single_range_ignores_the_others(client, analyst, catalog):
    client.force_login(analyst)
    extra = {"rangos-1-start": "2026-01-01", "rangos-1-end": "2026-01-31"}
    client.post(CREATE, payload(catalog, **extra))
    assert Load.objects.get().period_start == date(2026, 12, 7)


def test_ranges_cannot_overlap_or_exceed_the_maximum(client, analyst, catalog):
    client.force_login(analyst)
    data = payload(catalog, **ranges(("2026-01-01", "2026-03-31"), ("2026-03-31", "2026-04-30")))
    assert "repetir fechas" in client.post(CREATE, data).context["form"].errors["mode"][0]
    many = ranges(*[(f"2026-0{month}-01", f"2026-0{month}-05") for month in range(1, 5)])
    data = payload(catalog, **many) | {"rangos-TOTAL_FORMS": 4}
    assert client.post(CREATE, data).context["form"].errors
    assert not Load.objects.exists()


def test_four_month_limit_only_applies_to_plants(client, analyst, admin, catalog):
    dates = {"rangos-0-start": "2026-01-01", "rangos-0-end": "2026-05-01"}
    client.force_login(analyst)
    form = client.post(CREATE, payload(catalog, **dates)).context["form"]
    assert "4 meses" in form.ranges.forms[0].errors["end"][0]
    client.post(CREATE, payload(catalog, **dates | {"rangos-0-end": "2026-04-30"}))
    assert Load.objects.count() == 1
    client.force_login(admin)
    client.post(CREATE, payload(catalog, plants=[catalog["puembo"].pk], **dates))
    assert Load.objects.count() == 2


@pytest.mark.parametrize(
    ("start", "expected"),
    [
        (date(2026, 1, 1), date(2026, 4, 30)),
        (date(2026, 10, 31), date(2027, 2, 28)),
        (date(2026, 9, 15), date(2027, 1, 14)),
    ],
)
def test_last_allowed_day(start, expected):
    assert last_allowed_day(start, 4) == expected


def test_admin_loads_one_file_for_every_plant(client, admin, catalog):
    StructureVersion.objects.create(category=catalog["water"], number=1, is_current=True)
    every = [catalog["puembo"].pk, catalog["pifo"].pk]
    client.force_login(admin)
    page = client.get(CREATE)
    assert "Todas las plantas" in page.text and not page.context["form"]["plants"].value()
    client.post(CREATE, payload(catalog, plants=every))
    assert set(Load.objects.values_list("plant_id", flat=True)) == set(every)

    # Agua solo la entrega Puembo: la otra planta no crea una carga.
    Load.objects.all().delete()
    client.post(CREATE, payload(catalog, plants=every, category=catalog["water"].pk))
    assert Load.objects.get().plant_id == catalog["puembo"].pk


def test_plant_user_cannot_choose_a_plant_of_others(client, analyst, catalog):
    analyst.plants.add(catalog["pifo"])
    other = Plant.objects.create(name="Aves Bucay")
    PlantCategory.objects.create(plant=other, category=catalog["antibiotics"])
    client.force_login(analyst)
    response = client.post(CREATE, payload(catalog, plants=[other.pk]))
    assert "plants" in response.context["form"].errors
    assert not Load.objects.exists()


def test_admin_must_choose_a_plant_that_delivers_the_category(client, admin, catalog):
    StructureVersion.objects.create(category=catalog["water"], number=1, is_current=True)
    client.force_login(admin)
    assert "plants" in client.post(CREATE, payload(catalog)).context["form"].errors
    data = payload(catalog, plants=[catalog["pifo"].pk], category=catalog["water"].pk)
    errors = client.post(CREATE, data).context["form"].errors
    assert "entrega esta categoría" in errors["category"][0]


@pytest.mark.parametrize(
    ("changes", "field", "message"),
    [
        ({"rangos-0-start": None}, "start", "Escriba la fecha"),
        ({"rangos-0-start": "2026-12-20"}, "end", "anterior"),
        ({"rangos-0-start": "2099-01-01", "rangos-0-end": "2099-01-02"}, "start", "futura"),
        ({"file": None}, "file", "Seleccione"),
        ({"file": ("datos.xls", b"x")}, "file", ".xls antiguos"),
        ({"file": ("datos.xlsx", b"no es excel")}, "file", "dañado"),
    ],
)
def test_invalid_data_is_explained(client, analyst, catalog, changes, field, message):
    if changes.get("file"):
        changes = {"file": SimpleUploadedFile(*changes["file"])}
    client.force_login(analyst)
    form = client.post(CREATE, payload(catalog, **changes)).context["form"]
    errors = form.errors if field == "file" else form.ranges.forms[0].errors
    assert message in errors[field][0]
    assert not FileRecord.objects.exists()


def test_big_file_is_rejected(client, analyst, catalog, monkeypatch):
    monkeypatch.setattr("apps.uploads.forms.upload.get_int_parameter", lambda key, default: 0)
    client.force_login(analyst)
    errors = client.post(CREATE, payload(catalog)).context["form"].errors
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
