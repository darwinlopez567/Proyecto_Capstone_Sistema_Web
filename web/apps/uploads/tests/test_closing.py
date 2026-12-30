from datetime import date, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.history.models import ReopeningRequest
from apps.uploads.models import Load, NoDataPeriod
from apps.uploads.services import closed_periods, period_options
from apps.uploads.services.closing import closed_until
from core.delivery_rules import DeliveryRule
from core.infrastructure import EltClient
from core.models import Parameter, PlantCategory

from .test_uploads import payload

pytestmark = pytest.mark.django_db
CREATE = reverse("uploads:create")
FRIDAY = DeliveryRule("SEMANAL", 5)


@pytest.fixture
def catalog(plant, category, owner):
    from apps.structures.models import StructureVersion

    category.frequency = "SEMANAL"
    category.save()
    PlantCategory.objects.create(plant=plant, category=category)
    StructureVersion.objects.create(category=category, number=1, is_current=True)
    owner.categories.set([category])
    return {"antibiotics": category}


@pytest.mark.parametrize(
    ("rule", "today", "expected"),
    [
        # La semana del 14 al 20 vence el viernes 25 y con 3 días de gracia recibe datos hasta el 28.
        (FRIDAY, date(2026, 12, 28), date(2026, 12, 13)),
        (FRIDAY, date(2026, 12, 29), date(2026, 12, 20)),
        (DeliveryRule("SEMANAL", 5, same_week=True), date(2026, 12, 29), date(2026, 12, 27)),
        # Noviembre vence el 5 de diciembre y cierra después del 8.
        (DeliveryRule("MENSUAL", month_day=5), date(2026, 12, 8), date(2026, 10, 31)),
        (DeliveryRule("MENSUAL", month_day=5), date(2026, 12, 9), date(2026, 11, 30)),
        (DeliveryRule("EVENTUAL"), date(2026, 12, 29), None),
    ],
)
def test_a_period_closes_after_the_grace_days(rule, today, expected):
    assert closed_until(rule, today, 3) == expected


def test_only_plant_users_have_closed_periods(owner, admin, plant, category, catalog):
    pair = (plant.pk, category.pk)
    assert closed_periods(owner, date(2026, 12, 29)).until == {pair: date(2026, 12, 20)}
    assert closed_periods(admin, date(2026, 12, 29)).until == {}
    Parameter.objects.create(key="dias_gracia_entrega", value="4")
    from django.core.cache import cache

    cache.clear()
    assert closed_periods(owner, date(2026, 12, 29)).until == {pair: date(2026, 12, 13)}


def dates(weeks_ago):
    start = timezone.localdate() - timedelta(weeks=weeks_ago)
    return {"rangos-0-start": start.isoformat(), "rangos-0-end": start.isoformat()}


def test_plant_cannot_load_a_closed_period_but_admin_can(client, owner, admin, catalog):
    client.force_login(owner)
    response = client.post(CREATE, payload(catalog, **dates(6)))
    assert "El periodo ya se cerró: ABA Puembo hasta el" in response.content.decode()
    assert not Load.objects.exists()
    client.post(CREATE, payload(catalog, **dates(0)))
    assert Load.objects.count() == 1
    client.force_login(admin)
    client.post(CREATE, payload(catalog, **dates(6)))
    assert Load.objects.count() == 2


def test_plant_historic_load_is_not_blocked(client, owner, catalog):
    client.force_login(owner)
    client.post(CREATE, payload(catalog, mode="historico"))
    assert Load.objects.get().is_historic


def test_a_load_saved_in_time_cannot_run_after_the_period_closes(
    client, owner, catalog, make_load, monkeypatch
):
    calls = []
    monkeypatch.setattr(EltClient, "process_file", lambda self, file_id: calls.append(file_id))
    load = make_load(status=Load.Status.PENDING, period_start=date(2025, 1, 6), period_end=date(2025, 1, 12))
    client.force_login(owner)
    page = client.post(reverse("uploads:execute", args=[load.original_file_id]), follow=True)
    assert "El periodo se cerró antes de ejecutar esta carga" in page.content.decode()
    assert not calls


def test_closed_period_cannot_be_declared_without_data(client, owner, catalog, category):
    client.force_login(owner)
    week = period_options(timezone.localdate())["SEMANAL"][8]
    data = {"category": category.pk, "period": week["start"], "reason": "No hubo producción esa semana."}
    response = client.post(reverse("uploads:no_data_create"), data)
    assert "El periodo ya se cerró" in response.content.decode()
    assert not NoDataPeriod.objects.exists()


def test_plant_loads_a_reopened_week_until_the_window_ends(client, owner, plant, category, catalog):
    start = timezone.localdate() - timedelta(weeks=6)
    request = ReopeningRequest.objects.create(
        plant=plant,
        category=category,
        user=owner,
        period_start=start,
        period_end=start,
        reason="Resultados con retraso",
        status="APROBADA",
        open_until=timezone.localdate(),
    )
    client.force_login(owner)
    client.post(CREATE, payload(catalog, **dates(6)))
    assert Load.objects.count() == 1
    response = client.post(CREATE, payload(catalog, **dates(7)))
    assert "Solo está reabierto: ABA Puembo del" in response.content.decode()
    request.open_until -= timedelta(days=1)
    request.save()
    client.post(CREATE, payload(catalog, **dates(6)))
    assert Load.objects.count() == 1


def test_reopened_link_fills_the_form(client, owner, plant, category, catalog):
    start = timezone.localdate() - timedelta(weeks=6)
    ReopeningRequest.objects.create(
        plant=plant,
        category=category,
        user=owner,
        period_start=start,
        period_end=start + timedelta(days=1),
        reason="Resultados con retraso",
        status="APROBADA",
        open_until=timezone.localdate(),
    )
    client.force_login(owner)
    link = {"plant": plant.pk, "category": category.pk, "start": start.isoformat()}
    page = client.get(CREATE, link)
    form = page.context["form"]
    assert form["category"].value() == category.pk
    first = form.ranges.forms[0]
    assert (first["start"].value(), first["end"].value()) == (start, start + timedelta(days=1))
    assert "Periodo reabierto" in page.text
    client.post(
        f"{CREATE}?plant={plant.pk}&category={category.pk}&start={start}", payload(catalog, **dates(6))
    )
    assert Load.objects.get().period_start == start
    # Sin una reapertura vigente el formulario se abre vacío.
    for wrong in ({"start": "2020-01-06"}, {"start": "x"}, {"plant": "999"}, {"category": "x"}):
        assert "Periodo reabierto" not in client.get(CREATE, link | wrong).text
