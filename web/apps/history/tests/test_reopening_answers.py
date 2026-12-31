from datetime import date, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.history.models import ReopeningRequest
from apps.uploads.models import NoDataPeriod
from apps.uploads.services import ClosedPeriods, Window, closed_periods, period_options
from core.models import Parameter, PlantCategory

pytestmark = pytest.mark.django_db
INBOX = reverse("monitoring:reopening_inbox")
PAIR = (1, 1)
WEEK = (date(2026, 12, 14), date(2026, 12, 20))


@pytest.fixture
def pair(catalog):
    category = catalog["antibiotics"]
    category.frequency = "SEMANAL"
    category.save()
    PlantCategory.objects.create(plant=catalog["puembo"], category=category)
    return catalog["puembo"].pk, category.pk


@pytest.fixture
def week():
    option = period_options(timezone.localdate())["SEMANAL"][8]
    return date.fromisoformat(option["start"]), date.fromisoformat(option["end"])


@pytest.fixture
def item(catalog, analyst, pair, week):
    return ReopeningRequest.objects.create(
        plant=catalog["puembo"],
        category=catalog["antibiotics"],
        period_start=week[0],
        period_end=week[1],
        reason="El laboratorio entregó tarde.",
        user=analyst,
    )


def url(action, item):
    return reverse(f"monitoring:reopening_{action}", args=[item.pk])


def test_approving_opens_only_that_period(client, admin, analyst, item, pair, week):
    today = timezone.localdate()
    assert closed_periods(analyst, today).is_closed(pair, *week)
    client.force_login(admin)
    client.post(url("approve", item))
    item.refresh_from_db()
    assert (item.status, item.resolved_by) == ("APROBADA", admin)
    assert item.open_until == today + timedelta(days=3) and item.is_open
    closed = closed_periods(analyst, today)
    assert not closed.is_closed(pair, *week)
    assert closed.is_closed(pair, week[0] - timedelta(days=1), week[1])
    assert closed.is_closed(pair, week[0], week[1] + timedelta(days=1))
    assert AuditLog.objects.filter(action="aprobar_reapertura").count() == 1


def test_the_window_closes_again(analyst, item, pair, week):
    today = timezone.localdate()
    ReopeningRequest.objects.update(status="APROBADA", open_until=today)
    assert not closed_periods(analyst, today).is_closed(pair, *week)
    ReopeningRequest.objects.update(open_until=today - timedelta(days=1))
    assert closed_periods(analyst, today).is_closed(pair, *week)
    item.refresh_from_db()
    assert not item.is_open


def test_window_days_are_a_parameter(client, admin, item):
    Parameter.objects.create(key="dias_ventana_reapertura", value="5")
    client.force_login(admin)
    client.post(url("approve", item))
    item.refresh_from_db()
    assert item.open_until == timezone.localdate() + timedelta(days=5)


def test_rejecting_needs_an_answer_that_the_plant_sees(client, admin, analyst, item, pair, week):
    client.force_login(admin)
    page = client.post(url("reject", item), {"answer": ""})
    assert "answer" in page.context["form"].errors
    client.post(url("reject", item), {"answer": "Esos datos ya se cargaron."})
    item.refresh_from_db()
    assert item.status == "RECHAZADA" and item.open_until is None
    assert closed_periods(analyst, timezone.localdate()).is_closed(pair, *week)
    client.force_login(analyst)
    assert "Esos datos ya se cargaron." in client.get(reverse("monitoring:reopenings")).text


def test_only_the_admin_answers(client, analyst, item):
    client.force_login(analyst)
    assert client.post(url("approve", item)).status_code == 403
    assert client.post(url("reject", item), {"answer": "Rechazada por la planta"}).status_code == 403
    item.refresh_from_db()
    assert item.is_pending


def test_a_request_is_answered_once(client, admin, item):
    client.force_login(admin)
    assert client.get(url("approve", item)).status_code == 405
    client.post(url("approve", item))
    page = client.post(url("reject", item), {"answer": "Ya no corresponde."}, follow=True)
    assert "ya fue respondida" in page.text
    client.post(url("approve", item))
    item.refresh_from_db()
    assert item.status == "APROBADA"
    assert AuditLog.objects.filter(action__endswith="_reapertura").count() == 1


def test_the_tab_counts_the_pending_requests(client, admin, item):
    client.force_login(admin)
    assert "Solicitudes de reapertura (1)" in client.get(INBOX).text
    client.post(url("approve", item))
    assert "Solicitudes de reapertura (1)" not in client.get(INBOX).text


def test_monitoring_shows_the_reopened_period(client, admin, analyst, item, pair, week):
    client.force_login(admin)
    client.post(url("approve", item))
    client.force_login(analyst)
    page = client.get(reverse("monitoring:detail", args=pair)).text
    assert "Reabierto hasta el" in page and f"period={week[0]}" not in page
    board = client.get(reverse("monitoring:index"), {"week": week[0].isoformat()}).text
    assert "Reabierto" in board


def test_reopened_period_can_be_declared_without_data(client, admin, analyst, item, week):
    client.force_login(admin)
    client.post(url("approve", item))
    client.force_login(analyst)
    data = {"category": item.category_id, "period": week[0].isoformat(), "reason": "No hubo producción."}
    client.post(reverse("uploads:no_data_create"), data)
    assert NoDataPeriod.objects.count() == 1


@pytest.mark.parametrize(
    ("start", "end", "closed"),
    [
        (date(2026, 12, 14), date(2026, 12, 20), False),
        (date(2026, 12, 15), date(2026, 12, 16), False),
        # Los días posteriores al cierre no necesitan reapertura.
        (date(2026, 12, 14), date(2026, 12, 27), False),
        (date(2026, 12, 13), date(2026, 12, 20), True),
        (date(2026, 12, 7), date(2026, 12, 8), True),
        (date(2026, 12, 21), date(2026, 12, 27), False),
    ],
)
def test_ranges_with_a_reopened_week(start, end, closed):
    periods = ClosedPeriods({PAIR: date(2026, 12, 20)}, {PAIR: [Window(*WEEK, date(2027, 1, 1))]})
    assert periods.is_closed(PAIR, start, end) is closed


def test_consecutive_reopened_weeks_can_be_loaded_together():
    first = Window(date(2026, 12, 7), date(2026, 12, 13), date(2027, 1, 1))
    periods = ClosedPeriods({PAIR: date(2026, 12, 20)}, {PAIR: [first, Window(*WEEK, date(2027, 1, 1))]})
    assert not periods.is_closed(PAIR, date(2026, 12, 7), date(2026, 12, 20))
