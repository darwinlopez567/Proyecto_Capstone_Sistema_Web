from datetime import date

import pytest

from core.delivery_rules import DeliveryRule
from core.models import Category

MONDAY = date(2026, 12, 21)


@pytest.mark.parametrize(
    "rule, start, expected",
    [
        (DeliveryRule("SEMANAL", 5), MONDAY, date(2027, 1, 1)),
        (DeliveryRule("SEMANAL", 5, same_week=True), MONDAY, date(2026, 12, 25)),
        (DeliveryRule("SEMANAL", 1), MONDAY, date(2026, 12, 28)),
        (DeliveryRule("MENSUAL", month_day=5), date(2026, 12, 1), date(2027, 1, 5)),
        (DeliveryRule("MENSUAL", month_day=31), date(2027, 1, 1), date(2027, 2, 28)),
        (DeliveryRule("MENSUAL", month_day=31), date(2027, 3, 1), date(2027, 4, 30)),
        (DeliveryRule("EVENTUAL"), MONDAY, None),
    ],
)
def test_deadline(rule, start, expected):
    assert rule.deadline(start) == expected


def test_rule_ignores_what_its_frequency_does_not_use():
    weekly = Category(frequency="SEMANAL", deadline_day=3, month_day=10)
    assert weekly.delivery_rule == DeliveryRule("SEMANAL", 3)
    assert Category(frequency="EVENTUAL", deadline_day=3).delivery_rule == DeliveryRule("EVENTUAL")


def test_rule_without_a_configured_day_uses_the_default():
    assert Category(frequency="SEMANAL").delivery_rule.weekday == 5
    assert Category(frequency="MENSUAL").delivery_rule.month_day == 5


def test_text():
    assert DeliveryRule("SEMANAL", 3, True).text == "Semanal, hasta el miércoles de la misma semana"
    assert DeliveryRule("MENSUAL", month_day=10).text == "Mensual, hasta el día 10 del mes siguiente"
    assert DeliveryRule("EVENTUAL").text == "Cuando haya datos"
