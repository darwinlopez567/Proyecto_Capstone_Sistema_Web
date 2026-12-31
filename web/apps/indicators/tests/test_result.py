import pytest
from django.urls import reverse

from apps.indicators.services.charts import goal_card, percent_text
from apps.indicators.services.factory import result_board


@pytest.fixture
def results(lab):
    lab(1, 20250310, {"Tilosina": "C", "Penicilina": "NC", "Mohos": "NA"})
    lab(2, 20260115, {"Tilosina": "C", "Penicilina": "C"})
    lab(3, 20260120, {"Salmonella spp.": "NC", "Mohos": "C"}, plant=1, business_id=None)
    lab(4, 20260121, {"Mohos": "NA"}, plant=1)
    lab(5, 20260122, {"Tilosina": "NC"}, is_current=False)
    return lab


def build(user, **filters):
    data = result_board(user, {key: str(value) for key, value in filters.items()}).build()
    cards = {card.title: card.value for card in data.cards}
    return cards, {chart.title: values(chart) for chart in data.charts + data.analysis_charts}, data


def values(chart) -> dict:
    return {point["label"]: point["text"] for point in chart.points}


def test_compliance_ignores_na_and_replaced_results(admin, results):
    cards, charts, _ = build(admin)
    assert cards == {
        "Cumplimiento general": "66,7 %",
        "Muestras analizadas": "3",
        "Total de datos": "6",
        "Muestras no conformes": "2",
    }
    assert charts["Cumplimiento por categoría"] == {"Microbiología": "50,0 %", "Antibióticos": "75,0 %"}
    assert charts["Cumplimiento de patógenos"] == {"Salmonella spp.": "0,0 %"}


def test_evolution_keeps_the_months_without_data_in_its_place(admin, results):
    _, charts, _ = build(admin)
    evolution = charts["Evolución del cumplimiento por año y mes"]
    assert len(evolution) == 11
    assert evolution["Mar 2025"] == "50,0 %" and evolution["Abr 2025"] == ""


def test_date_lists_only_show_what_has_data(admin, results):
    filters = {item.name: item for item in result_board(admin, {"year": "2025"}).filters.filters}
    assert [year for year, _ in filters["year"].options] == [2026, 2025]
    assert filters["month"].options == [(3, "Marzo")]
    cards, _, _ = build(admin, year=2025)
    assert cards["Total de datos"] == "2"
    cards, _, _ = build(admin, month=1)
    assert cards["Total de datos"] == "4"


def test_analysis_filters_only_change_their_section(admin, results):
    before, all_charts, _ = build(admin)
    tilosina = results.analyses["Tilosina"]
    after, charts, data = build(admin, category=tilosina.category_id, analysis=tilosina.pk)
    assert after == before
    assert charts["Cumplimiento por categoría"] == all_charts["Cumplimiento por categoría"]
    tones = {point["label"]: point["tone"] for point in data.analysis_charts[0].points}
    assert tones == {"Tilosina": "main", "Penicilina": "muted"}
    assert charts["Evolución por año y mes: Tilosina"]["Ene 2026"] == "100,0 %"


def test_business_and_plant_charts_need_more_than_one(admin, results, plants):
    results(6, 20260122, {"Tilosina": "NC"}, plant=1, business_id=None)
    _, charts, _ = build(admin)
    assert charts["Por planta: Antibióticos"] == {"Aves Bucay": "0,0 %", "ABA Puembo": "75,0 %"}
    assert charts["Por negocio: Antibióticos"] == {"Sin negocio": "0,0 %", "Consumo Ecuador": "75,0 %"}
    _, charts, _ = build(admin, plant=plants[0].pk)
    assert not any(title.startswith("Por planta") for title in charts)


def test_manager_only_counts_the_own_plant(manager, results):
    assert build(manager)[0]["Total de datos"] == "4"


def test_almost_perfect_is_not_shown_as_perfect():
    assert percent_text(99.97) == "99,9 %" and percent_text(100) == "100,0 %"
    assert goal_card("x", (9997, 10000)).tone == "warn"
    assert goal_card("x", (10, 10)).tone == "ok"
    assert goal_card("x", (8, 10)).tone == "bad"


def test_page_shows_the_filters_and_keeps_them_between_tabs(client, admin, results):
    client.force_login(admin)
    html = client.get(reverse("indicators:result"), {"year": "2026", "category": "1"}).content.decode()
    for name in ("plant", "business", "line", "year", "month", "category", "analysis"):
        assert f'name="{name}"' in html
    assert f'{reverse("indicators:process")}?year=2026"' in html
