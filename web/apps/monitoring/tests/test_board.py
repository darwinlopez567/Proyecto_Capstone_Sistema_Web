from datetime import date, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.monitoring.services import CellStatus, Period, recent_weeks
from apps.monitoring.services.cells import cell_status
from apps.monitoring.services.factory import board_service
from apps.uploads.models import Load, LoadRow, NoDataPeriod
from apps.uploads.services import DeliveryStatus, upload_scope
from core.delivery_rules import DeliveryRule
from core.models import Category, Plant, PlantCategory
from core.permissions import Role

pytestmark = pytest.mark.django_db
BOARD = reverse("monitoring:index")
WEEK = Period("Semana 52", date(2026, 12, 21), date(2026, 12, 27))
DEADLINE = date(2027, 1, 1)
REASON = "No hubo producción por mantenimiento."


@pytest.fixture
def catalog():
    """Antibióticos es semanal, Costos mensual y Pesticidas cuando haya datos; Pifo no entrega Costos."""
    puembo, pifo = Plant.objects.create(name="ABA Puembo"), Plant.objects.create(name="Congelados Pifo")
    antibiotics = Category.objects.create(name="Antibióticos", frequency="SEMANAL", deadline_day=5)
    costs = Category.objects.create(name="Costos", frequency="MENSUAL", month_day=5)
    pesticides = Category.objects.create(name="Pesticidas", frequency="EVENTUAL")
    for plant in (puembo, pifo):
        PlantCategory.objects.create(plant=plant, category=antibiotics)
        PlantCategory.objects.create(plant=plant, category=pesticides)
    PlantCategory.objects.create(plant=puembo, category=costs)
    return {
        "puembo": puembo,
        "pifo": pifo,
        "antibiotics": antibiotics,
        "costs": costs,
        "pesticides": pesticides,
    }


@pytest.fixture
def admin(make_user):
    return make_user("admin@pronaca.com", Role.ADMIN)


@pytest.fixture
def analyst(make_user, catalog):
    user = make_user("planta@pronaca.com", plants=[catalog["puembo"]])
    user.categories.set([catalog["antibiotics"], catalog["costs"]])
    return user


def add_rows(catalog, user, day, category="antibiotics", plant="puembo", total=1):
    load = Load.objects.create(
        plant_id=catalog[plant].pk,
        category_id=catalog[category].pk,
        user_id=user.pk,
        period_start=day,
        period_end=day,
        status=Load.Status.VALID,
    )
    for number in range(total):
        LoadRow.objects.create(load=load, number=number + 2, data="{}", is_valid=True, sampled_on=day)


def declare(catalog, user, start, end, category="antibiotics", plant="puembo", **fields):
    return NoDataPeriod.objects.create(
        plant=catalog[plant],
        category=catalog[category],
        user=user,
        period_start=start,
        period_end=end,
        reason=REASON,
        **fields,
    )


def build(user, today=DEADLINE, week=WEEK):
    scope = upload_scope(user)
    return board_service().build(user, scope, scope.plants, week, today)


def texts(board):
    return {row.plant.name: [cell.text for cell in row.cells] for row in board.rows}


@pytest.mark.parametrize(
    "delivery, today, expected",
    [
        (DeliveryStatus.MISSING, DEADLINE, CellStatus.DUE),
        (DeliveryStatus.MISSING, DEADLINE + timedelta(days=1), CellStatus.OVERDUE),
        (DeliveryStatus.DELIVERED, date(2027, 3, 1), CellStatus.DELIVERED),
        (DeliveryStatus.NO_DATA, date(2027, 3, 1), CellStatus.NO_DATA),
    ],
)
def test_status_depends_on_the_deadline(delivery, today, expected):
    assert cell_status(delivery, DeliveryRule("SEMANAL", 5), WEEK.start, today) == expected
    assert cell_status(delivery, DeliveryRule("EVENTUAL"), WEEK.start, today) == CellStatus.EVENTUAL


def test_matrix_shows_each_state(admin, catalog):
    assert texts(build(admin, date(2026, 12, 29))) == {
        "ABA Puembo": ["Vence 01/01", "Vence 05/01", "Cuando haya datos"],
        "Congelados Pifo": ["Vence 01/01", "No aplica", "Cuando haya datos"],
    }
    add_rows(catalog, admin, date(2026, 12, 27))
    add_rows(catalog, admin, date(2026, 12, 22), "pesticides")
    declare(catalog, admin, date(2026, 12, 1), date(2026, 12, 31), "costs")
    board = build(admin, date(2027, 1, 4))
    assert texts(board) == {
        "ABA Puembo": ["Entregado", "No hay datos", "Con datos"],
        "Congelados Pifo": ["Venció 01/01", "No aplica", "Cuando haya datos"],
    }
    assert (board.up_to_date, board.expected, board.percent) == (2, 3, 66)
    assert texts(build(admin, date(2027, 1, 5)))["Congelados Pifo"][0] == "Cerrado"
    assert [item.reason for item in board.reasons] == [REASON]
    assert texts(build(admin))["Congelados Pifo"][0] == "Vence hoy"


def test_reasons_only_explain_blue_cells(admin, catalog):
    declare(catalog, admin, WEEK.start, WEEK.end)
    declare(catalog, admin, WEEK.start, WEEK.end, plant="pifo", cancelled_at=timezone.now())
    declare(catalog, admin, date(2026, 12, 14), date(2026, 12, 20), plant="pifo")
    assert [item.plant.name for item in build(admin).reasons] == ["ABA Puembo"]
    add_rows(catalog, admin, WEEK.start)
    assert build(admin).reasons == []


def test_plant_exception_changes_its_period_and_deadline(admin, catalog):
    links = PlantCategory.objects.filter(plant=catalog["pifo"], category=catalog["antibiotics"])
    links.update(frequency="MENSUAL", month_day=10)
    add_rows(catalog, admin, date(2026, 12, 2), plant="pifo")
    assert texts(build(admin))["Congelados Pifo"][0] == "Entregado"
    assert texts(build(admin))["ABA Puembo"][0] == "Vence hoy"


def test_page_opens_on_the_last_finished_week_and_filters(client, admin, catalog):
    client.force_login(admin)
    last_week = recent_weeks(timezone.localdate())[1]
    declare(catalog, admin, last_week.start, last_week.end)
    page = client.get(BOARD)
    assert page.context["board"].week == last_week
    assert REASON in page.content.decode()

    page = client.get(BOARD, {"plant": catalog["pifo"].pk})
    assert [row.plant.name for row in page.context["rows"]] == ["Congelados Pifo"]
    page = client.get(BOARD, {"status": "sin_datos"})
    assert [row.plant.name for row in page.context["rows"]] == ["ABA Puembo"]
    page = client.get(BOARD, {"week": "otra", "plant": "999", "status": "x"})
    assert page.context["board"].week == last_week and len(page.context["rows"]) == 2


def test_plant_user_sees_only_their_plants_and_categories(client, analyst, admin, catalog):
    last_week = recent_weeks(timezone.localdate())[1]
    declare(catalog, admin, last_week.start, last_week.end, plant="pifo")
    client.force_login(analyst)
    page = client.get(BOARD)
    content = page.content.decode()
    assert "Congelados Pifo" not in content and REASON not in content
    assert [category.name for category in page.context["board"].categories] == ["Antibióticos", "Costos"]
    allowed = client.get(reverse("monitoring:detail", args=[catalog["puembo"].pk, catalog["costs"].pk]))
    assert allowed.status_code == 200
    for plant, category in [("pifo", "antibiotics"), ("puembo", "pesticides")]:
        url = reverse("monitoring:detail", args=[catalog[plant].pk, catalog[category].pk])
        assert client.get(url).status_code == 404


def test_managers(client, make_user, catalog):
    client.force_login(make_user("gerente@pronaca.com", Role.PLANT_MANAGER, plants=[catalog["pifo"]]))
    content = client.get(BOARD).content.decode()
    assert "Congelados Pifo" in content and "ABA Puembo" not in content
    client.force_login(make_user("general@pronaca.com", Role.GENERAL_MANAGER))
    assert client.get(BOARD).status_code == 403


def test_user_without_plants_gets_an_explanation(client, make_user, catalog):
    client.force_login(make_user("nuevo@pronaca.com"))
    assert "No tiene plantas con categorías por entregar" in client.get(BOARD).content.decode()


def test_detail_shows_the_last_periods(client, admin, catalog):
    weeks = recent_weeks(timezone.localdate())
    add_rows(catalog, admin, weeks[1].start, total=2)
    add_rows(catalog, admin, weeks[1].end)
    declare(catalog, admin, weeks[2].start, weeks[2].end)
    client.force_login(admin)
    page = client.get(reverse("monitoring:detail", args=[catalog["puembo"].pk, catalog["antibiotics"].pk]))
    history = page.context["history"]
    assert [row.status for row in history[1:4]] == [
        CellStatus.DELIVERED,
        CellStatus.NO_DATA,
        CellStatus.OVERDUE,
    ]
    assert "3 filas válidas" in page.content.decode() and REASON in page.content.decode()


def test_detail_of_not_applicable_or_eventual(client, admin, catalog):
    client.force_login(admin)
    url = reverse("monitoring:detail", args=[catalog["pifo"].pk, catalog["costs"].pk])
    assert client.get(url).status_code == 404
    url = reverse("monitoring:detail", args=[catalog["pifo"].pk, catalog["pesticides"].pk])
    page = client.get(url)
    assert {row.status for row in page.context["history"]} == {CellStatus.EVENTUAL}
    assert "Sin plazo" in page.content.decode()
