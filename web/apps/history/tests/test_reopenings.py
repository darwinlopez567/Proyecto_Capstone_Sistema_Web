from datetime import date

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from apps.audit.models import AuditLog
from apps.history.models import ReopeningRequest
from apps.uploads.services import period_options
from core.menu import build_menu
from core.models import PlantCategory

pytestmark = pytest.mark.django_db
LIST = reverse("monitoring:reopenings")
INBOX = reverse("monitoring:reopening_inbox")
CREATE = reverse("monitoring:reopening_create")
REASON = "El laboratorio entregó tarde los resultados."


@pytest.fixture(autouse=True)
def schedule(catalog):
    for category in (catalog["antibiotics"], catalog["water"]):
        category.frequency = "SEMANAL"
        category.save()
        for plant in (catalog["puembo"], catalog["pifo"]):
            PlantCategory.objects.create(plant=plant, category=category)


def week(weeks_ago):
    return period_options(timezone.localdate())["SEMANAL"][weeks_ago]["start"]


def payload(catalog, **fields):
    data = {"plant": catalog["puembo"].pk, "category": catalog["antibiotics"].pk, "period": week(8)}
    return data | {"reason": REASON} | fields


@pytest.fixture
def make_request(catalog, analyst):
    def make(plant="puembo", category="antibiotics", **fields):
        defaults = {"user": analyst, "period_start": date(2026, 10, 5), "period_end": date(2026, 10, 11)}
        return ReopeningRequest.objects.create(
            plant=catalog[plant], category=catalog[category], reason=REASON, **defaults | fields
        )

    return make


def test_plant_requests_a_closed_period(client, analyst, catalog):
    client.force_login(analyst)
    page = client.post(CREATE, payload(catalog), follow=True)
    item = ReopeningRequest.objects.get()
    assert (item.plant, item.category, item.user) == (catalog["puembo"], catalog["antibiotics"], analyst)
    assert item.period_start.isoformat() == week(8)
    assert item.is_pending and item.reason == REASON
    assert "Pendiente" in page.text and REASON in page.text
    assert AuditLog.objects.filter(action="solicitar_reapertura").count() == 1


@pytest.mark.parametrize("reason", ["", "          ", "tarde"])
def test_the_reason_is_required(client, analyst, catalog, reason):
    client.force_login(analyst)
    response = client.post(CREATE, payload(catalog, reason=reason))
    assert "reason" in response.context["form"].errors
    assert not ReopeningRequest.objects.exists()


def test_only_closed_periods_can_be_requested(client, analyst, catalog):
    client.force_login(analyst)
    offered = client.get(CREATE).context["form"].available[catalog["puembo"].pk][catalog["antibiotics"].pk]
    assert week(0) not in [period["start"] for period in offered]
    response = client.post(CREATE, payload(catalog, period=week(0)))
    assert "period" in response.context["form"].errors


def test_other_plants_and_categories_are_rejected(client, analyst, catalog):
    client.force_login(analyst)
    for field, value in (("plant", catalog["pifo"].pk), ("category", catalog["water"].pk)):
        response = client.post(CREATE, payload(catalog, **{field: value}))
        assert field in response.context["form"].errors
    assert not ReopeningRequest.objects.exists()


def test_a_period_has_one_pending_request(client, analyst, catalog, make_request):
    client.force_login(analyst)
    client.post(CREATE, payload(catalog))
    response = client.post(CREATE, payload(catalog))
    assert "period" in response.context["form"].errors
    assert ReopeningRequest.objects.count() == 1
    make_request()
    with pytest.raises(IntegrityError), transaction.atomic():
        make_request()
    make_request(status="RECHAZADA")


def test_admin_does_not_need_to_request(client, admin):
    client.force_login(admin)
    assert "sin pedir la reapertura" in client.get(CREATE).text
    assert client.get(LIST).url == INBOX
    assert CREATE not in client.get(INBOX).text


def test_each_user_sees_only_their_requests(client, analyst, admin, make_request):
    own = make_request()
    make_request(plant="pifo")
    make_request(category="water")
    client.force_login(analyst)
    assert list(client.get(LIST).context["requests"]) == [own]
    client.force_login(admin)
    assert len(client.get(INBOX).context["requests"]) == 3


def test_only_the_admin_opens_the_inbox(client, analyst, admin, make_request):
    pending = make_request()
    make_request(status="APROBADA")
    client.force_login(analyst)
    assert client.get(INBOX).status_code == 403
    assert INBOX not in client.get(reverse("monitoring:index")).text
    client.force_login(admin)
    assert list(client.get(INBOX).context["requests"]) == [pending]
    assert len(client.get(INBOX, {"estado": "todas"}).context["requests"]) == 2
    assert INBOX in client.get(reverse("monitoring:index")).text


def test_list_filters_by_status(client, analyst, make_request):
    make_request()
    rejected = make_request(status="RECHAZADA")
    client.force_login(analyst)
    assert list(client.get(LIST, {"estado": "RECHAZADA"}).context["requests"]) == [rejected]
    assert len(client.get(LIST, {"estado": "otro"}).context["requests"]) == 2


def test_only_the_author_cancels_while_pending(client, analyst, admin, make_request):
    item = make_request()
    url = reverse("monitoring:reopening_cancel", args=[item.pk])
    client.force_login(admin)
    client.post(url)
    item.refresh_from_db()
    assert item.is_pending
    client.force_login(analyst)
    client.post(url)
    item.refresh_from_db()
    assert item.status == "CANCELADA" and item.resolved_by == analyst
    client.post(url)
    assert AuditLog.objects.filter(action="cancelar_reapertura").count() == 1


def test_cannot_cancel_from_another_plant(client, make_user, catalog, make_request):
    client.force_login(make_user("otra@pronaca.com", plants=[catalog["pifo"]]))
    url = reverse("monitoring:reopening_cancel", args=[make_request().pk])
    assert client.post(url).status_code == 404


def test_monitoring_links_to_the_request(client, analyst, catalog):
    client.force_login(analyst)
    url = reverse("monitoring:detail", args=[catalog["puembo"].pk, catalog["antibiotics"].pk])
    start = week(8)
    assert f"period={start}" in client.get(url).text
    form = client.get(CREATE, {"category": catalog["antibiotics"].pk, "period": start}).context["form"]
    assert form.script_data["period"] == start
    client.post(CREATE, payload(catalog))
    page = client.get(url).text
    assert f"period={start}" not in page and "Reapertura pedida, sin respuesta" in page


def test_reopenings_are_a_tab_of_monitoring(client, analyst):
    client.force_login(analyst)
    for url in (reverse("monitoring:index"), LIST):
        page = client.get(url).text
        assert 'class="page-tabs"' in page and f'href="{LIST}"' in page
    menu = [item for section in build_menu(analyst, LIST) for item in section["items"]]
    assert [item["label"] for item in menu if item["active"]] == ["Monitoreo y alertas"]
    analyst._permissions_cache = {"reapertura": {"ver"}}
    labels = [item["label"] for section in build_menu(analyst, LIST) for item in section["items"]]
    assert labels == ["Inicio", "Reapertura de periodos"]
