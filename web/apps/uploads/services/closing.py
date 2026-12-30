# Cierre automático (HU-25): vencidos el plazo y los días de gracia, el periodo ya no recibe datos.

from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date, timedelta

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
class ClosedPeriods:
    """Hasta qué fecha está cerrada cada planta y categoría."""

    until: dict[Pair, date] = field(default_factory=dict)

    def is_closed(self, pair: Pair, start: date) -> bool:
        """El rango tiene al menos un día de un periodo cerrado."""
        return pair in self.until and start <= self.until[pair]

    def by_plant(self) -> dict[int, dict[int, str]]:
        """Fechas de cierre agrupadas por planta, para las pantallas."""
        grouped: dict[int, dict[int, str]] = {}
        for (plant_id, category_id), day in self.until.items():
            grouped.setdefault(plant_id, {})[category_id] = day.isoformat()
        return grouped

    def problem(self, plants: Iterable[Plant], category: Category, starts: Iterable[date]) -> str:
        """Mensaje con las plantas que ya no pueden cargar esas fechas; vacío si todas pueden."""
        first = min(starts, default=None)
        closed = [plant for plant in plants if first and self.is_closed((plant.pk, category.pk), first)]
        if not closed:
            return ""
        names = ", ".join(
            f"{plant.name} hasta el {self.until[plant.pk, category.pk]:%d/%m/%Y}" for plant in closed
        )
        return (
            f"El periodo ya se cerró: {names}. Elija fechas posteriores o pida la "
            "reapertura en «Monitoreo y alertas», pestaña «Reapertura de periodos»."
        )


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
    return ClosedPeriods(until)
