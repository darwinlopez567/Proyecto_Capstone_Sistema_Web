from datetime import date

import pytest
from django.utils import timezone

from apps.indicators.services.factory import impact_board
from apps.indicators.services.impact import minutes_text


@pytest.fixture(autouse=True)
def today(monkeypatch):
    monkeypatch.setattr(timezone, "localdate", lambda *args: date(2026, 12, 31))


def build(user, **filters):
    board = impact_board(user, {key: str(value) for key, value in filters.items()}).build()
    charts = {
        chart.title: [(point["label"], point["text"], point["tone"]) for point in chart.points]
        for chart in board.charts
    }
    return {card.title: (card.value, card.note) for card in board.cards}, charts


def test_compares_before_and_now_without_the_historic(admin, add_load):
    add_load(date(2026, 12, 1), total=1000, start=date(2019, 1, 1), days=5, is_historic=True)
    add_load(date(2026, 12, 21), rejected=2)
    add_load(date(2026, 12, 24))
    cards, charts = build(admin)
    assert cards == {
        "Datos correctos": ("80,0 %", "Antes: 20 %"),
        "Días para actualizar los indicadores": ("3,0", "Antes: 7 días"),
        "Tiempo de demora de la consolidación": ("1,5 min", "Antes: 6 horas"),
    }
    assert charts["Días de espera de la información"] == [
        ("Antes", "5,0", "before"),
        ("Dic 2026", "3,0", "main"),
    ]
    assert charts["% de registros rechazados"] == [
        ("Antes", "80,0 %", "before"),
        ("Dic 2026", "20,0 %", "main"),
    ]
    assert charts["% de entregas a tiempo"] == [("Dic 2026", "100,0 %", "main")]


def test_weekday_is_an_average_of_plants_or_a_count_for_one(admin, plants, add_load):
    add_load(date(2026, 12, 14), start=date(2026, 12, 7))
    add_load(date(2026, 12, 14), start=date(2026, 12, 7), plant=1)
    add_load(date(2026, 12, 21))
    _, charts = build(admin)
    average = charts["Plantas que envían su información cada día de la semana (promedio)"]
    assert average[0] == ("Lunes", "1,5", "main") and len(average) == 5
    _, charts = build(admin, plant=plants[0].pk)
    assert charts["Veces que la planta envió su información, por día"][0] == ("Lunes", "2", "main")


def test_one_day_of_loads_cannot_measure_the_update(admin, add_load):
    add_load(date(2026, 12, 21))
    cards, _ = build(admin)
    assert cards["Días para actualizar los indicadores"] == ("", "Antes: 7 días")


def test_only_historic_has_no_impact_yet(admin, add_load):
    add_load(date(2026, 12, 1), start=date(2019, 1, 1), is_historic=True)
    cards, charts = build(admin)
    assert not any(value for value, _ in cards.values())
    assert not any(charts.values())


def test_delay_uses_the_unit_that_reads_best():
    assert [minutes_text(value) for value in (0, 0.5, 1.25, 90)] == ["1 s", "30 s", "1,2 min", "1,5 h"]
