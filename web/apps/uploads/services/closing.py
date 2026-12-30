# Cierre automático (HU-25): vencidos el plazo y los días de gracia, el periodo ya no recibe datos,
# salvo que el administrador apruebe su reapertura (HU-24).

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta

from apps.uploads.repositories import OpenWindowRepository
from core.delivery_rules import DeliveryRule
from core.models import Category, Plant
from core.parameters import get_int_parameter
from core.permissions import Role
from core.repositories import CatalogRepository

GRACE_DAYS = 3
Pair = tuple[int, int]  # planta y categoría


def grace_days() -> int:
    return get_int_parameter("dias_gracia_entrega", GRACE_DAYS)


def closing_day(rule: DeliveryRule, period_start: date, grace: int) -> date | None:
    """Último día en que el periodo recibe datos; None si no tiene plazo."""
    deadline = rule.deadline(period_start)
    return deadline and deadline + timedelta(days=grace)


def closed_until(rule: DeliveryRule, today: date, grace: int) -> date | None:
    """Último día del periodo cerrado más reciente; None si la categoría no tiene plazo."""
    if rule.deadline(today) is None:
        return None
    weekly = rule.frequency == Category.Frequency.WEEKLY
    start = today - timedelta(days=today.weekday()) if weekly else today.replace(day=1)
    while closing_day(rule, start, grace) >= today:
        previous = start - timedelta(days=1)
        start = previous - timedelta(days=6) if weekly else previous.replace(day=1)
    following = start + timedelta(days=7) if weekly else (start + timedelta(days=31)).replace(day=1)
    return following - timedelta(days=1)


@dataclass(frozen=True)
class Window:
    """Periodo cerrado que se puede cargar hasta el día until."""

    start: date
    end: date
    until: date


@dataclass(frozen=True)
class ClosedPeriods:
    """Hasta qué fecha está cerrada cada planta y categoría, y qué periodos se reabrieron."""

    until: dict[Pair, date] = field(default_factory=dict)
    windows: dict[Pair, list[Window]] = field(default_factory=dict)

    def is_closed(self, pair: Pair, start: date, end: date) -> bool:
        """El rango tiene al menos un día cerrado fuera de los periodos reabiertos."""
        if pair not in self.until or start > self.until[pair]:
            return False
        last, day = min(end, self.until[pair]), start
        for window in self.windows.get(pair, []):
            if window.start <= day <= window.end:
                day = window.end + timedelta(days=1)
        return day <= last

    def by_plant(self) -> dict[int, dict[int, str]]:
        """Fechas de cierre agrupadas por planta, para las pantallas."""
        return _by_plant({pair: day.isoformat() for pair, day in self.until.items()})

    def reopened_by_plant(self) -> dict[int, dict[int, list[dict]]]:
        """Periodos reabiertos agrupados por planta, para las pantallas."""
        return _by_plant(
            {
                pair: [{"start": item.start.isoformat(), "end": item.end.isoformat()} for item in windows]
                for pair, windows in self.windows.items()
            }
        )

    def problem(self, plants: Iterable[Plant], category: Category, ranges: Iterable[tuple]) -> str:
        """Mensaje con las plantas que ya no pueden cargar esas fechas; vacío si todas pueden."""
        ranges = list(ranges)
        closed = [
            plant
            for plant in plants
            if any(self.is_closed((plant.pk, category.pk), start, end) for start, end in ranges)
        ]
        if not closed:
            return ""
        names = ", ".join(
            f"{plant.name} hasta el {self.until[plant.pk, category.pk]:%d/%m/%Y}" for plant in closed
        )
        reopened = ", ".join(
            f"{plant.name} del {window.start:%d/%m/%Y} al {window.end:%d/%m/%Y}"
            for plant in closed
            for window in self.windows.get((plant.pk, category.pk), [])
        )
        return (
            f"El periodo ya se cerró: {names}. "
            + (f"Solo está reabierto: {reopened}. " if reopened else "")
            + "Elija fechas posteriores o pida la reapertura en «Monitoreo y alertas», "
            "pestaña «Pedir reapertura»."
        )


def _by_plant(values: dict[Pair, object]) -> dict[int, dict[int, object]]:
    grouped: dict[int, dict[int, object]] = {}
    for (plant_id, category_id), value in values.items():
        grouped.setdefault(plant_id, {})[category_id] = value
    return grouped


def open_windows(today: date) -> dict[Pair, list[Window]]:
    """Reaperturas aprobadas que siguen vigentes, ordenadas por periodo."""
    windows: dict[Pair, list[Window]] = {}
    for plant_id, category_id, start, end, until in OpenWindowRepository().current(today):
        windows.setdefault((plant_id, category_id), []).append(Window(start, end, until))
    return windows


def closed_periods(user, today: date) -> ClosedPeriods:
    """Periodos cerrados para el usuario; al administrador no se le cierra ninguno."""
    if user.role == Role.ADMIN:
        return ClosedPeriods()
    grace = grace_days()
    allowed = user.allowed_plant_ids()
    until = {
        (plant_id, category_id): closed
        for plant_id, rules in CatalogRepository().delivery_rules().items()
        if allowed is None or plant_id in allowed
        for category_id, rule in rules.items()
        if (closed := closed_until(rule, today, grace))
    }
    return ClosedPeriods(until, open_windows(today))
