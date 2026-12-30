from datetime import date

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.uploads.models import Load, LoadRow, NoDataPeriod
from apps.uploads.services import DeliveryStatus, period_options
from apps.uploads.services.factory import delivery_service
from core.models import Category, Plant, PlantCategory
from core.permissions import Role
from core.repositories import CatalogRepository

pytestmark = pytest.mark.django_db
INDEX = reverse("uploads:index")
LIST = reverse("uploads:no_data")
CREATE = reverse("uploads:no_data_create")
REASON = "Esta semana no hubo producción por mantenimiento."


@pytest.fixture
def catalog():
    """Antibióticos es semanal en las dos plantas; Costos es mensual y Pesticidas cuando haya datos."""
    puembo, pifo = Plant.objects.create(name="ABA Puembo"), Plant.objects.create(name="Congelados Pifo")
    antibiotics = Category.objects.create(name="Antibióticos", frequency="SEMANAL")
    costs = Category.objects.create(name="Costos", frequency="MENSUAL")
    pesticides = Category.objects.create(name="Pesticidas", frequency="EVENTUAL")
    for plant, category in [
        (puembo, antibiotics),
        (pifo, antibiotics),
        (puembo, costs),
        (puembo, pesticides),
    ]:
        PlantCategory.objects.create(plant=plant, category=category)
    return {
        "puembo": puembo,
        "pifo": pifo,
        "antibiotics": antibiotics,
        "costs": costs,
        "pesticides": pesticides,
    }


@pytest.fixture
def analyst(make_user, catalog):
    user = make_user("planta@pronaca.com", plants=[catalog["puembo"]])
    user.categories.set([catalog["antibiotics"], catalog["costs"], catalog["pesticides"]])
    return user


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


def option(frequency="SEMANAL", index=0):
    return period_options(timezone.localdate())[frequency][index]


def limits(item):
    return date.fromisoformat(item["start"]), date.fromisoformat(item["end"])


def payload(catalog, **changes):
    data = {"category": catalog["antibiotics"].pk, "period": option()["start"], "reason": REASON}
    return data | changes


def declare(catalog, user, plant="puembo", **fields):
    start, end = limits(option())
    defaults = {
        "category": catalog["antibiotics"],
        "period_start": start,
        "period_end": end,
        "reason": REASON,
    }
    return NoDataPeriod.objects.create(plant=catalog[plant], user=user, **defaults | fields)


def add_data(catalog, user, plant="puembo", **fields):
    """Una carga ejecutada con una fila del periodo actual."""
    start, end = limits(option())
    load = Load.objects.create(
        plant_id=catalog[plant].pk,
        category_id=catalog["antibiotics"].pk,
        user_id=user.pk,
        period_start=start,
        period_end=end,
        status=Load.Status.VALID,
    )
    defaults = {"number": 2, "data": "{}", "is_valid": True, "sampled_on": start}
    return LoadRow.objects.create(load=load, **defaults | fields)


def status(catalog, plant="puembo", category="antibiotics", frequency="SEMANAL"):
    ids = [catalog["puembo"].pk, catalog["pifo"].pk]
    found = delivery_service().statuses(ids, frequency, *limits(option(frequency)))
    return found.get((catalog[plant].pk, catalog[category].pk))


def test_declared_period_is_saved_with_its_reason_and_is_not_missing(client, analyst, catalog):
    assert status(catalog) == DeliveryStatus.MISSING
    client.force_login(analyst)
    assert client.post(CREATE, payload(catalog)).url == LIST

    period = NoDataPeriod.objects.get()
    assert (period.plant, period.category, period.user) == (
        catalog["puembo"],
        catalog["antibiotics"],
        analyst,
    )
    assert (period.period_start, period.period_end, period.reason) == (*limits(option()), REASON)
    assert status(catalog) == DeliveryStatus.NO_DATA
    assert status(catalog, "pifo") == DeliveryStatus.MISSING
    entry = AuditLog.objects.get(action="declarar_sin_datos")
    assert REASON in entry.new_value and "ABA Puembo" in entry.new_value


def test_monthly_category_uses_the_whole_month(client, analyst, catalog, periods_open):
    client.force_login(analyst)
    month = option("MENSUAL", 1)
    client.post(CREATE, payload(catalog, category=catalog["costs"].pk, period=month["start"]))
    period = NoDataPeriod.objects.get()
    assert (period.period_start, period.period_end) == limits(month)


@pytest.mark.parametrize(
    "changes, message",
    [
        ({"reason": ""}, "Escriba el motivo."),
        ({"reason": "   nada    "}, "al menos 10 caracteres"),
        ({"reason": "x" * 501}, "500"),
        ({"period": ""}, "Seleccione el periodo."),
        ({"period": "2020-01-06"}, "Seleccione un periodo de la lista."),
        ({"period": "otra cosa"}, "Seleccione un periodo de la lista."),
    ],
)
def test_invalid_data_is_rejected(client, analyst, catalog, changes, message):
    client.force_login(analyst)
    response = client.post(CREATE, payload(catalog, **changes))
    assert message in response.content.decode()
    assert not NoDataPeriod.objects.exists()


def test_category_delivered_only_when_there_is_data_cannot_be_declared(client, analyst, catalog):
    client.force_login(analyst)
    assert "Pesticidas" not in client.get(CREATE).content.decode()
    client.post(CREATE, payload(catalog, category=catalog["pesticides"].pk))
    assert not NoDataPeriod.objects.exists()
    assert status(catalog, category="pesticides") is None


def test_period_with_data_cannot_be_declared(client, analyst, catalog):
    add_data(catalog, analyst)
    client.force_login(analyst)
    response = client.post(CREATE, payload(catalog))
    assert "Ya hay datos cargados de ese periodo: ABA Puembo." in response.content.decode()
    assert not NoDataPeriod.objects.exists()


@pytest.mark.parametrize(
    "fields", [{"is_valid": False}, {"is_current": False}, {"sampled_on": date(2020, 1, 1)}]
)
def test_rejected_replaced_or_other_dates_are_not_a_delivery(analyst, catalog, fields):
    add_data(catalog, analyst, **fields)
    assert status(catalog) == DeliveryStatus.MISSING


def test_same_period_cannot_be_declared_twice(client, analyst, catalog):
    declare(catalog, analyst)
    client.force_login(analyst)
    response = client.post(CREATE, payload(catalog))
    assert "Ya se declaró ese periodo sin datos: ABA Puembo." in response.content.decode()
    with pytest.raises(IntegrityError), transaction.atomic():
        declare(catalog, analyst)
    assert NoDataPeriod.objects.count() == 1


def test_two_people_declaring_at_once_do_not_break_the_page(client, analyst, catalog, monkeypatch):
    declare(catalog, analyst)
    repository = "apps.uploads.repositories.DeliveryRepository.declared"
    monkeypatch.setattr(repository, lambda *args: set())
    client.force_login(analyst)
    response = client.post(CREATE, payload(catalog))
    assert "Otra persona acaba de declarar este periodo." in response.content.decode()


def test_data_that_arrives_later_counts_as_delivered(client, analyst, catalog):
    declare(catalog, analyst)
    add_data(catalog, analyst)
    assert status(catalog) == DeliveryStatus.DELIVERED
    client.force_login(analyst)
    assert "Se entregó después" in client.get(LIST).content.decode()


def test_administrator_declares_several_plants_with_the_same_reason(client, admin, catalog):
    client.force_login(admin)
    plants = [catalog["puembo"].pk, catalog["pifo"].pk]
    client.post(CREATE, payload(catalog, plants=plants))
    assert set(NoDataPeriod.objects.values_list("plant_id", "reason")) == {(pk, REASON) for pk in plants}


def test_only_plants_that_deliver_the_category_are_declared(client, admin, catalog):
    client.force_login(admin)
    month = option("MENSUAL")["start"]
    plants = [catalog["puembo"].pk, catalog["pifo"].pk]
    client.post(CREATE, payload(catalog, plants=plants, category=catalog["costs"].pk, period=month))
    assert [period.plant for period in NoDataPeriod.objects.all()] == [catalog["puembo"]]


def test_plants_with_different_frequency_are_declared_separately(client, admin, catalog, monkeypatch):
    frequencies = {
        catalog["puembo"].pk: {catalog["antibiotics"].pk: "SEMANAL"},
        catalog["pifo"].pk: {catalog["antibiotics"].pk: "MENSUAL"},
    }
    monkeypatch.setattr(CatalogRepository, "frequencies_by_plant", lambda self: frequencies)
    client.force_login(admin)
    plants = [catalog["puembo"].pk, catalog["pifo"].pk]
    response = client.post(CREATE, payload(catalog, plants=plants))
    assert "Declárelas por separado" in response.content.decode()


def test_plant_user_cannot_declare_or_see_another_plant(client, analyst, admin, catalog):
    declare(catalog, admin, "pifo", reason="Motivo de la otra planta")
    client.force_login(analyst)
    client.post(CREATE, payload(catalog, plants=[catalog["pifo"].pk]))
    assert not NoDataPeriod.objects.filter(user=analyst, plant=catalog["pifo"]).exists()
    assert "Motivo de la otra planta" not in client.get(LIST).content.decode()
    other = NoDataPeriod.objects.get(plant=catalog["pifo"])
    assert client.post(reverse("uploads:no_data_cancel", args=[other.pk])).status_code == 404


def test_cancelling_keeps_the_record_and_the_period_is_missing_again(client, analyst, catalog):
    period = declare(catalog, analyst)
    client.force_login(analyst)
    client.post(reverse("uploads:no_data_cancel", args=[period.pk]))
    period.refresh_from_db()
    assert period.cancelled_at and period.cancelled_by_id == analyst.pk
    assert status(catalog) == DeliveryStatus.MISSING
    assert AuditLog.objects.filter(action="anular_sin_datos").count() == 1
    client.post(CREATE, payload(catalog))
    assert NoDataPeriod.objects.filter(cancelled_at__isnull=True).count() == 1


def test_only_the_author_or_an_administrator_can_cancel(client, analyst, admin, make_user, catalog):
    period = declare(catalog, analyst)
    colleague = make_user("colega@pronaca.com", plants=[catalog["puembo"]])
    colleague.categories.set([catalog["antibiotics"]])
    url = reverse("uploads:no_data_cancel", args=[period.pk])

    client.force_login(colleague)
    assert "Anular la declaración" not in client.get(LIST).content.decode()
    client.post(url)
    period.refresh_from_db()
    assert period.cancelled_at is None

    client.force_login(admin)
    client.post(url)
    period.refresh_from_db()
    assert period.cancelled_by_id == admin.pk


def test_managers_without_upload_permission_are_blocked(client, make_user, catalog):
    client.force_login(make_user("gerente@pronaca.com", Role.PLANT_MANAGER, plants=[catalog["puembo"]]))
    assert client.get(LIST).status_code == 403
    assert client.post(CREATE, payload(catalog)).status_code == 403


def test_uploads_page_shows_the_button_and_the_latest_declarations(client, analyst, catalog):
    client.force_login(analyst)
    assert CREATE in client.get(INDEX).content.decode()
    declare(catalog, analyst)
    assert REASON in client.get(INDEX).content.decode()
