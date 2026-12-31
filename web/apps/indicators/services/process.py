# Pestaña Proceso: cómo cargan sus datos las plantas.

from collections import Counter, defaultdict
from collections.abc import Callable
from dataclasses import dataclass

from apps.indicators.repositories.loads import LoadFact, LoadFactRepository
from apps.uploads.repositories import CORRECTED, DOWNLOADED, EMAILED, PENDING
from apps.uploads.services.error_files import FOLLOW_UP

from .charts import Card, Chart, compliance_bars, compliance_line, goal_card, monthly, number, percent, point
from .deliveries import LATE, MISSING, ON_TIME, Delivery
from .error_types import ErrorTypes
from .filters import FilterBar
from .load_history import LoadHistory, average
from .periods import month_label, month_span, months_between
from .scope import Scope

FIX_GOAL = 5
TOP_ERRORS = 6
STATUS_LABELS = ("A tiempo", "Tarde", "No entregó")


@dataclass
class Board:
    cards: list[Card]
    charts: list[Chart]


def quality(loads: list[LoadFact]) -> tuple[int, int]:
    return sum(load.valid for load in loads), sum(load.total for load in loads)


def group_by(items: list, key: Callable) -> dict:
    groups = defaultdict(list)
    for item in items:
        groups[key(item)].append(item)
    return dict(groups)


class ProcessBoard:
    def __init__(
        self,
        scope: Scope,
        filters: FilterBar,
        history: LoadHistory,
        deliveries: list[Delivery],
        repository: LoadFactRepository,
        error_types: ErrorTypes,
    ):
        def chosen(items):
            return [item for item in items if filters.includes(item.plant_id, item.month)]

        self.scope = scope
        self.filters = filters
        self.repository = repository
        self.error_types = error_types
        self.loads = chosen(history.loads)
        self.first = chosen(history.first_loads)
        self.deliveries = chosen(deliveries)
        # Días en corregir de cada carga que llegó con errores y ya se corrigió.
        self.fixes = [
            (load, days)
            for load in self.first
            if load.rejected and not load.is_historic
            if (days := history.days_until_clean(load)) is not None
        ]
        self.continuous = filters.month is None
        self.single_plant = len({load.plant_id for load in self.loads} | self._plants_expected()) < 2

    def _plants_expected(self) -> set[int]:
        return {item.plant_id for item in self.deliveries}

    def build(self) -> Board:
        spans = [month_span(month) for month in self.filters.months]
        problems = self.repository.problems(self.scope, self.filters.plant_id, spans) if spans else Counter()
        cards = [
            goal_card("Datos correctos", quality(self.first)),
            self._deliveries_card(),
            self._fix_card(),
            self._errors_card(problems.total()),
        ]
        charts = [
            *self._quality_charts(),
            *self._fix_charts(),
            self._deliveries_chart(),
            self._monthly_columns("Registros cargados por mes", self.loads, lambda load: load.total),
            self._monthly_columns("Cargas hechas por mes", self._own_loads(), lambda load: 1),
            self._files_chart(),
            self._errors_chart(problems),
        ]
        return Board(cards, charts)

    def _own_loads(self) -> list[LoadFact]:
        """El histórico es un solo Excel de varios años: no cuenta como una carga de la planta."""
        return [load for load in self.loads if not load.is_historic]

    def _deliveries_card(self) -> Card:
        done = sum(item.status == ON_TIME for item in self.deliveries)
        value = percent((done, len(self.deliveries)))
        if value is None:
            return Card("Entregas a tiempo")
        note = f"{number(done)} de {number(len(self.deliveries))} entregas"
        return Card("Entregas a tiempo", f"{number(value, 1)} %", note)

    def _fix_card(self) -> Card:
        value = average(days for _, days in self.fixes)
        if value is None:
            return Card("Días en corregir los errores")
        good = value <= FIX_GOAL
        note = f"{'Cumple' if good else 'Pasa'} la meta ({FIX_GOAL} días)"
        return Card("Días en corregir los errores", number(value, 1), note, "ok" if good else "bad")

    def _errors_card(self, total: int) -> Card:
        if not self.loads:
            return Card("Errores encontrados")
        rows = sum(load.rejected for load in self.loads)
        return Card(
            "Errores encontrados", number(total), f"En {number(rows)} registro{'' if rows == 1 else 's'}"
        )

    def _names(self, field: str) -> tuple[str, dict[int, str]]:
        return ("planta", self.scope.plants) if field == "plant_id" else ("categoría", self.scope.categories)

    def _quality_charts(self) -> list[Chart]:
        def bars(field: str) -> Chart:
            label, names = self._names(field)
            groups = group_by(self.first, lambda load: getattr(load, field))
            rows = [(names[pk], quality(loads)) for pk, loads in groups.items()]
            return compliance_bars(f"Datos correctos, por {label}", rows)

        if not self.single_plant:
            return [bars("plant_id"), bars("category_id")]
        months = {pk: quality(loads) for pk, loads in group_by(self.first, lambda load: load.month).items()}
        line = compliance_line("Datos correctos, por mes", months, continuous=self.continuous)
        line.wide = False
        return [bars("category_id"), line]

    def _fix_charts(self) -> list[Chart]:
        title = "Días en corregir los errores, por"

        def means(key: Callable) -> dict[int, float]:
            groups = group_by(self.fixes, lambda fix: key(fix[0]))
            return {pk: average(days for _, days in fixes) for pk, fixes in groups.items()}

        def bars(field: str) -> Chart:
            label, names = self._names(field)
            rows = sorted(means(lambda load: getattr(load, field)).items(), key=lambda row: -row[1])
            return Chart(
                f"{title} {label}", "bars", [point(names[pk], v, 1) for pk, v in rows], goal=FIX_GOAL
            )

        if not self.single_plant:
            return [bars("plant_id"), bars("category_id")]
        months = monthly(means(lambda load: load.month), continuous=self.continuous)
        columns = Chart(f"{title} mes", "columns", [point(*row, 1) for row in months], goal=FIX_GOAL)
        return [bars("category_id"), columns]

    def _deliveries_chart(self) -> Chart:
        counts = Counter((item.month, item.status) for item in self.deliveries)
        present = {month for month, _ in counts}
        months = months_between(present) if self.continuous else sorted(present)
        points = [
            {
                "label": month_label(month),
                "values": [counts[month, status] for status in (ON_TIME, LATE, MISSING)],
            }
            for month in months
        ]
        return Chart("Entregas por mes", "stack", points, "entregas", series=list(STATUS_LABELS))

    def _monthly_columns(self, title: str, loads: list[LoadFact], amount: Callable) -> Chart:
        totals = Counter()
        for load in loads:
            totals[load.month] += amount(load)
        rows = monthly(totals, continuous=self.continuous, empty=0)
        return Chart(title, "columns", [point(*row) for row in rows])

    def _files_chart(self) -> Chart:
        counts = Counter()
        for row in self.repository.error_files(load.id for load in self._own_loads() if load.rejected):
            if row["corrected"]:
                counts[CORRECTED] += 1
            elif row["errors_downloaded_at"]:
                counts[DOWNLOADED] += 1
            else:
                counts[EMAILED if row["emailed"] else PENDING] += 1
        order = (CORRECTED, DOWNLOADED, EMAILED, PENDING) if counts else ()
        points = [point(FOLLOW_UP[key][0], counts[key]) for key in order]
        return Chart("Qué pasó con los archivos con errores", "bars", points)

    def _errors_chart(self, problems: Counter) -> Chart:
        rows = self.error_types.group(problems).most_common(TOP_ERRORS)
        return Chart("Errores más frecuentes", "bars", [point(*row) for row in rows])
