# Tarjetas y gráficos que arma cada pestaña. indicators.js solo los dibuja.

import math
from collections.abc import Iterable
from dataclasses import dataclass, field

from apps.indicators.repositories.results import Tally

from .periods import month_label, months_between

GOAL = 100
WARNING_FROM = 90
MAIN, BEFORE, MUTED = "main", "before", "muted"


def number(value: float, decimals: int = 0) -> str:
    """1234.5 se escribe 1.234,5."""
    return f"{value:,.{decimals}f}".translate(str.maketrans(",.", ".,"))


def percent(tally: Tally) -> float | None:
    good, total = tally
    return 100 * good / total if total else None


def percent_text(value: float) -> str:
    """Un 99,97 % se escribe 99,9 %: solo dice 100 % cuando de verdad lo es."""
    if 99.9 < value < 100:
        value = math.floor(value * 10) / 10
    return f"{number(value, 1)} %"


@dataclass(frozen=True)
class Card:
    title: str
    value: str = ""  # vacío: aún no hay datos
    note: str = ""
    tone: str = ""  # ok, warn o bad cuando hay una meta


@dataclass
class Chart:
    title: str
    kind: str  # bars, columns, line o stack
    points: list[dict]
    unit: str = ""
    goal: float | None = None
    series: list[str] = field(default_factory=list)
    wide: bool = False

    @property
    def is_empty(self) -> bool:
        return not any(point.get("value") is not None or point.get("values") for point in self.points)

    def as_dict(self) -> dict:
        fields = ("title", "kind", "points", "unit", "goal", "series")
        return {name: getattr(self, name) for name in fields}


def point(label: str, value: float | None, decimals: int = 0, unit: str = "", tone: str = MAIN) -> dict:
    text = "" if value is None else percent_text(value) if unit == "%" else number(value, decimals)
    return {"label": label, "value": value, "text": text, "tone": tone}


def goal_card(title: str, tally: Tally) -> Card:
    """Tarjeta de un porcentaje con meta del 100 %."""
    value = percent(tally)
    if value is None:
        return Card(title)
    if value >= GOAL:
        note, tone = "Cumple la meta (100 %)", "ok"
    elif value >= WARNING_FROM:
        note, tone = "Cerca de la meta (100 %)", "warn"
    else:
        note, tone = "Lejos de la meta (100 %)", "bad"
    return Card(title, percent_text(value), note, tone)


def compliance_bars(title: str, tallies: Iterable[tuple[str, Tally]], highlighted: str = "") -> Chart:
    """Barras con meta del 100 %, de la más baja a la más alta."""
    rows = [(name, percent(tally)) for name, tally in tallies if tally[1]]
    rows.sort(key=lambda row: (row[1], row[0]))
    points = [
        point(name, value, unit="%", tone=MUTED if highlighted and name != highlighted else MAIN)
        for name, value in rows
    ]
    return Chart(title, "bars", points, "%", GOAL)


def monthly(values: dict[int, float], *, continuous: bool, empty=None) -> list[tuple[str, float | None]]:
    """Valores por mes. Si se eligió un solo mes de varios años, no se agregan los meses de en medio."""
    months = months_between(values) if continuous else sorted(values)
    return [(month_label(month), values.get(month, empty)) for month in months]


def compliance_line(title: str, tallies: dict[int, Tally], *, continuous: bool) -> Chart:
    values = {month: value for month, tally in tallies.items() if (value := percent(tally)) is not None}
    points = [point(label, value, unit="%") for label, value in monthly(values, continuous=continuous)]
    return Chart(title, "line", points, "%", GOAL, wide=len(points) > 12)
