# Qué se entregó a tiempo, tarde o no se entregó, según el calendario de entregas (HU-26).

from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta

from django.utils import timezone

from apps.indicators.repositories.loads import LoadFact, LoadFactRepository
from core.delivery_rules import DeliveryRule
from core.models import Category
from core.repositories import CatalogRepository

from .periods import month_of

ON_TIME, LATE, MISSING = "on_time", "late", "missing"


@dataclass(frozen=True)
class Delivery:
    plant_id: int
    category_id: int
    start: date
    status: str

    @property
    def month(self) -> int:
        """Mes del periodo que se entrega, no el mes en que venció."""
        return month_of(self.start)


def period_start(rule: DeliveryRule, day: date) -> date:
    if rule.frequency == Category.Frequency.WEEKLY:
        return day - timedelta(days=day.weekday())
    return day.replace(day=1)


def next_period(rule: DeliveryRule, start: date) -> date:
    return period_start(
        rule, start + timedelta(days=7 if rule.frequency == Category.Frequency.WEEKLY else 31)
    )


class DeliveryHistory:
    def __init__(self, loads: LoadFactRepository, catalogs: CatalogRepository):
        self.loads = loads
        self.catalogs = catalogs

    def build(self, scope, facts: list[LoadFact], today: date) -> list[Delivery]:
        rules = {
            (plant_id, category_id): rule
            for plant_id, categories in self.catalogs.delivery_rules().items()
            for category_id, rule in categories.items()
            if rule.frequency != Category.Frequency.EVENTUAL
        }
        arrivals: dict[tuple[int, int], dict[date, date]] = defaultdict(dict)
        for plant_id, category_id, day, moment in self.loads.first_arrivals(scope):
            if rule := rules.get((plant_id, category_id)):
                start, arrived = period_start(rule, day), timezone.localtime(moment).date()
                periods = arrivals[plant_id, category_id]
                periods[start] = min(arrived, periods.get(start, arrived))
        deliveries = [
            Delivery(*pair, start, ON_TIME if arrived <= rules[pair].deadline(start) else LATE)
            for pair, periods in arrivals.items()
            for start, arrived in periods.items()
        ]
        return deliveries + self._missing(scope, facts, rules, arrivals, today)

    def _missing(self, scope, facts, rules, arrivals, today: date) -> list[Delivery]:
        """Periodos vencidos sin datos, desde que cada planta empezó a usar el sistema."""
        in_use: dict[int, date] = {}
        for load in facts:
            if not load.is_historic:
                in_use.setdefault(load.plant_id, load.day)
        if not in_use:
            return []
        # El periodo que vencía al empezar pudo iniciar hasta dos meses antes.
        since = min(in_use.values()) - timedelta(days=62)
        excused = self.loads.declared(scope)
        for plant_id, category_id, day in self.loads.historic_days(scope, since):
            if rule := rules.get((plant_id, category_id)):
                excused.add((plant_id, category_id, period_start(rule, day)))
        plants = in_use.keys() & {plant.pk for plant in self.catalogs.active_plants()}
        categories = scope.categories.keys() & {item.pk for item in self.catalogs.active_categories()}
        missing = []
        for (plant_id, category_id), rule in rules.items():
            if plant_id not in plants or category_id not in categories:
                continue
            start = period_start(rule, in_use[plant_id] - timedelta(days=62))
            while (deadline := rule.deadline(start)) < today:
                answered = (
                    start in arrivals[plant_id, category_id] or (plant_id, category_id, start) in excused
                )
                if deadline >= in_use[plant_id] and not answered:
                    missing.append(Delivery(plant_id, category_id, start, MISSING))
                start = next_period(rule, start)
        return missing
