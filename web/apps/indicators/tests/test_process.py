from datetime import date, timedelta

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.indicators.services import deliveries as delivery_module
from apps.indicators.services.factory import process_board
from apps.uploads.models import NoDataPeriod

from .conftest import WEEK

TUESDAY = date(2026, 12, 22)


@pytest.fixture(autouse=True)
def today(monkeypatch):
    monkeypatch.setattr(timezone, "localdate", lambda *args: date(2026, 12, 31))


def build(user, **filters):
    board = process_board(user, {key: str(value) for key, value in filters.items()}).build()
    return {card.title: card for card in board.cards}, {chart.title: chart for chart in board.charts}


def values(chart) -> dict:
    return {point["label"]: point.get("text") or point.get("values") for point in chart.points}


def test_correct_data_counts_only_the_first_load_of_each_period(admin, add_load):
    add_load(TUESDAY, rejected=1)
    add_load(date(2026, 12, 24))
    cards, _ = build(admin)
    assert cards["Datos correctos"].value == "90,0 %"
    assert cards["Datos correctos"].tone == "warn"
    assert cards["Errores encontrados"].value == "1"


def test_days_to_fix_go_from_the_first_load_to_the_clean_one(admin, add_load):
    add_load(TUESDAY, rejected=2)
    add_load(date(2026, 12, 23), rejected=1)
    add_load(date(2026, 12, 24))
    cards, charts = build(admin)
    assert cards["Días en corregir los errores"].value == "2,0"
    assert cards["Días en corregir los errores"].tone == "ok"
    assert values(charts["Días en corregir los errores, por categoría"]) == {"Antibióticos": "2,0"}


def test_historic_counts_for_data_but_not_as_a_load(admin, add_load):
    add_load(date(2026, 11, 3), total=100, start=date(2019, 1, 1), days=5, is_historic=True)
    add_load(TUESDAY)
    cards, charts = build(admin)
    assert values(charts["Registros cargados por mes"]) == {"Nov 2026": "100", "Dic 2026": "10"}
    assert values(charts["Cargas hechas por mes"]) == {"Dic 2026": "1"}
    assert cards["Entregas a tiempo"].note == "1 de 1 entregas"


def test_deliveries_are_on_time_late_or_missing(admin, add_load):
    # El plazo de la semana del 14 es el viernes 25: ABA Puembo empieza el 8 y Aves Bucay carga tarde.
    add_load(date(2026, 12, 8), start=date(2026, 12, 7))
    add_load(date(2026, 12, 28), plant=1)
    _, charts = build(admin)
    # La semana del 30 de noviembre vencía el 11 de diciembre y la planta ya usaba el sistema.
    assert values(charts["Entregas por mes"]) == {"Nov 2026": [0, 0, 1], "Dic 2026": [1, 1, 1]}


def test_periods_before_using_the_system_or_without_data_are_not_missing(admin, add_load, plants, categories):
    add_load(date(2026, 12, 21))
    NoDataPeriod.objects.create(
        plant=plants[0],
        category=categories[0],
        period_start=WEEK - timedelta(days=7),
        period_end=WEEK - timedelta(days=1),
        reason="No hubo muestras esa semana",
        user=admin,
    )
    cards, _ = build(admin)
    assert cards["Entregas a tiempo"].note == "1 de 1 entregas"


def test_a_month_ends_in_the_next_one():
    rule = delivery_module.DeliveryRule("MENSUAL", month_day=5)
    assert delivery_module.next_period(rule, date(2026, 1, 1)) == date(2026, 2, 1)
    assert delivery_module.next_period(rule, date(2026, 12, 1)) == date(2027, 1, 1)


def test_one_plant_sees_months_instead_of_plants(admin, plants, add_load):
    add_load(TUESDAY, rejected=1)
    add_load(TUESDAY, plant=1)
    _, charts = build(admin)
    assert "Datos correctos, por planta" in charts and "Datos correctos, por mes" not in charts
    _, charts = build(admin, plant=plants[0].pk)
    assert "Datos correctos, por planta" not in charts
    assert values(charts["Datos correctos, por mes"]) == {"Dic 2026": "90,0 %"}
    assert len(charts) == 9


def test_errors_are_grouped_by_type_and_filtered_by_date(admin, add_load):
    add_load(TUESDAY, rejected=3)
    add_load(date(2026, 11, 10), rejected=2, start=date(2026, 11, 2))
    _, charts = build(admin)
    assert values(charts["Errores más frecuentes"]) == {"Dato obligatorio vacío": "5"}
    cards, charts = build(admin, year=2026, month=12)
    assert values(charts["Errores más frecuentes"]) == {"Dato obligatorio vacío": "3"}
    assert cards["Errores encontrados"].note == "En 3 registros"


def test_follow_up_of_error_files(admin, add_load):
    add_load(TUESDAY, rejected=1, error_file_id=1, is_current=False)
    add_load(TUESDAY, rejected=1, error_file_id=2, plant=1, errors_downloaded_at=timezone.now())
    _, charts = build(admin)
    assert values(charts["Qué pasó con los archivos con errores"]) == {
        "Corregido y recargado": "1",
        "Descargado": "1",
        "Enviado por correo": "0",
        "Sin descargar": "0",
    }


def test_manager_only_sees_the_own_plant_and_cannot_change_it(client, manager, plants, add_load):
    add_load(TUESDAY)
    add_load(TUESDAY, plant=1, total=500)
    client.force_login(manager)
    html = client.get(reverse("indicators:process"), {"plant": plants[1].pk}).content.decode()
    assert "ABA Puembo" in html and "Aves Bucay" not in html
    assert 'name="plant"' not in html and ">500<" not in html


def test_without_data_it_says_so(client, admin, categories):
    client.force_login(admin)
    for name in ("process", "result", "impact"):
        assert "Aún no hay datos" in client.get(reverse(f"indicators:{name}")).content.decode()


def test_requires_permission(client, make_user):
    client.force_login(make_user("planta@pronaca.com"))
    for name in ("index", "result", "impact", "settings"):
        assert client.get(reverse(f"indicators:{name}")).status_code == 403
