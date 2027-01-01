# Semáforo de entregas por planta y categoría (HU-27).

from collections import Counter
from dataclasses import dataclass
from datetime import date

from django.db.models import Q

from apps.uploads.models import NoDataPeriod
from apps.uploads.services import (
    DeliveryService,
    DeliveryStatus,
    NoDataService,
    PeriodDelivery,
    UploadScope,
    Window,
    closing_day,
    grace_days,
    month_option,
    open_windows,
    period_options,
)
from core.delivery_rules import DeliveryRule
from core.models import Category, Plant
from core.repositories import CatalogRepository

from .cells import Cell, CellStatus, cell_status

WEEKLY, MONTHLY, EVENTUAL = Category.Frequency.WEEKLY, Category.Frequency.MONTHLY, Category.Frequency.EVENTUAL
EXPECTED = (CellStatus.DELIVERED, CellStatus.NO_DATA, CellStatus.DUE, CellStatus.OVERDUE)


@dataclass(frozen=True)
class Period:
    label: str
    start: date
    end: date

    @classmethod
    def of(cls, option: dict) -> "Period":
        return cls(option["label"], date.fromisoformat(option["start"]), date.fromisoformat(option["end"]))


@dataclass(frozen=True)
class Row:
    plant: Plant
    cells: list[Cell]

    def has(self, status: str) -> bool:
        return any(cell.status == status for cell in self.cells)


@dataclass(frozen=True)
class Board:
    week: Period
    month: Period
    categories: list[Category]
    rows: list[Row]
    reasons: list[NoDataPeriod]

    @property
    def counts(self) -> dict[str, int]:
        found = Counter(cell.status for row in self.rows for cell in row.cells)
        return {status.name.lower(): found[status] for status in CellStatus}

    @property
    def expected(self) -> int:
        """Entregas con plazo: no cuentan las de «cuando haya datos» ni las que no aplican."""
        return sum(self.counts[status.name.lower()] for status in EXPECTED)

    @property
    def up_to_date(self) -> int:
        return self.counts["delivered"] + self.counts["no_data"]

    @property
    def percent(self) -> int:
        return self.up_to_date * 100 // self.expected if self.expected else 0


@dataclass(frozen=True)
class HistoryRow:
    label: str
    status: CellStatus
    deadline: date | None
    delivery: PeriodDelivery
    closes_on: date | None = None
    is_closed: bool = False
    reopened_until: date | None = None


def recent_weeks(today: date) -> list[Period]:
    return [Period.of(option) for option in period_options(today)[WEEKLY]]


def _is_closed(rule: DeliveryRule, start: date, grace: int, today: date) -> bool:
    closes_on = closing_day(rule, start, grace)
    return closes_on is not None and today > closes_on


def _reopened_until(windows: list[Window], start: date) -> date | None:
    """Último día para cargar un periodo reabierto; None si no se reabrió."""
    return max((item.until for item in windows if item.start <= start <= item.end), default=None)


class BoardService:
    def __init__(self, deliveries: DeliveryService, no_data: NoDataService, catalogs: CatalogRepository):
        self.deliveries = deliveries
        self.no_data = no_data
        self.catalogs = catalogs

    def build(self, user, scope: UploadScope, plants: list[Plant], week: Period, today: date) -> Board:
        """Las categorías semanales se miran en la semana elegida y las mensuales en el mes en que empieza."""
        month = Period.of(month_option(week.start))
        periods = {WEEKLY: week, MONTHLY: month, EVENTUAL: week}
        ids = [plant.pk for plant in plants]
        found = self.deliveries.statuses(ids, WEEKLY, week.start, week.end)
        found |= self.deliveries.statuses(ids, MONTHLY, month.start, month.end)
        with_data = self.deliveries.with_data(ids, week.start, week.end)
        rules = self.catalogs.delivery_rules()
        grace, windows = grace_days(), open_windows(today)

        def cell(plant: Plant, category: Category) -> Cell:
            rule = rules.get(plant.pk, {}).get(category.pk)
            if rule is None:
                return Cell(plant, category, CellStatus.NOT_APPLICABLE)
            start = periods[rule.frequency].start
            pair = (plant.pk, category.pk)
            status = cell_status(found.get(pair, DeliveryStatus.MISSING), rule, start, today)
            deadline = rule.deadline(start)
            return Cell(
                plant,
                category,
                status,
                deadline,
                is_closed=_is_closed(rule, start, grace, today),
                is_reopened=_reopened_until(windows.get(pair, []), start) is not None,
                is_today=deadline == today,
                has_data=pair in with_data,
            )

        rows = [Row(plant, [cell(plant, category) for category in scope.categories]) for plant in plants]
        return Board(week, month, scope.categories, rows, self._reasons(user, rows, rules, periods))

    def _reasons(self, user, rows: list[Row], rules: dict, periods: dict[str, Period]) -> list[NoDataPeriod]:
        """Motivos de las celdas «No hay datos», en el mismo orden de la matriz."""
        cells = [cell for row in rows for cell in row.cells if cell.status == CellStatus.NO_DATA]
        if not cells:
            return []
        matches = Q()
        for period in periods.values():
            matches |= Q(period_start=period.start, period_end=period.end)
        declared = {
            (item.plant_id, item.category_id, item.period_start, item.period_end): item
            for item in self.no_data.history(user).filter(matches, cancelled_at__isnull=True)
        }
        found = []
        for cell in cells:
            period = periods[rules[cell.plant.pk][cell.category.pk].frequency]
            found.append(declared.get((cell.plant.pk, cell.category.pk, period.start, period.end)))
        return [item for item in found if item]

    def rule(self, plant: Plant, category: Category) -> DeliveryRule | None:
        return self.catalogs.delivery_rules().get(plant.pk, {}).get(category.pk)

    def history(self, plant: Plant, category: Category, rule: DeliveryRule, today: date) -> list[HistoryRow]:
        """Últimos periodos de una planta y categoría. Las que no tienen plazo se muestran por mes."""
        options = period_options(today)[WEEKLY if rule.frequency == WEEKLY else MONTHLY]
        periods = [Period.of(option) for option in options]
        limits = [(period.start, period.end) for period in periods]
        grace, windows = grace_days(), open_windows(today).get((plant.pk, category.pk), [])
        deliveries = self.deliveries.history(plant.pk, category.pk, limits)
        return [
            HistoryRow(
                period.label,
                cell_status(delivery.status, rule, period.start, today),
                rule.deadline(period.start),
                delivery,
                closing_day(rule, period.start, grace),
                _is_closed(rule, period.start, grace, today),
                _reopened_until(windows, period.start),
            )
            for period, delivery in zip(periods, deliveries, strict=True)
        ]
