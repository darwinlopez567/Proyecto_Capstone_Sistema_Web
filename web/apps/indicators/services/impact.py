# Pestaña Impacto: cómo se trabajaba antes del sistema y cómo se trabaja ahora.
# El histórico no cuenta: es información de antes y se mezclaría con la de ahora.

from collections import Counter, defaultdict
from datetime import date

from apps.indicators.repositories.loads import LoadFact

from .charts import BEFORE, Card, Chart, monthly, number, percent, percent_text, point
from .deliveries import ON_TIME, Delivery
from .filters import FilterBar
from .load_history import LoadHistory, average
from .process import Board, group_by, quality

WEEKDAYS = ("Lunes", "Martes", "Miércoles", "Jueves", "Viernes", "Sábado", "Domingo")
SERIES = ["Antes del sistema", "Con el sistema"]


def minutes_text(minutes: float) -> str:
    if minutes < 1:
        return f"{max(round(minutes * 60), 1)} s"
    if minutes < 60:
        return f"{number(minutes, 1)} min"
    return f"{number(minutes / 60, 1)} h"


def plural(value: int, singular: str, many: str) -> str:
    return f"{number(value)} {singular if value == 1 else many}"


class ImpactBoard:
    def __init__(
        self,
        filters: FilterBar,
        history: LoadHistory,
        deliveries: list[Delivery],
        before: dict[str, int],
    ):
        def chosen(items):
            return [item for item in items if filters.includes(item.plant_id, item.month)]

        self.filters = filters
        self.before = before
        self.loads = [load for load in chosen(history.loads) if not load.is_historic]
        self.first = [load for load in chosen(history.first_loads) if not load.is_historic]
        self.deliveries = chosen(deliveries)
        self.waits = {load: history.days_until_clean(load) for load in self.first}
        self.continuous = filters.month is None
        self.single_plant = filters.plant_id is not None

    def build(self) -> Board:
        return Board(
            [self._quality_card(), self._update_card(), self._delay_card()],
            [self._wait_chart(), self._rejected_chart(), self._deliveries_chart(), self._weekday_chart()],
        )

    def _quality_card(self) -> Card:
        value = percent(quality(self.first))
        text = "" if value is None else percent_text(value)
        return Card("Datos correctos", text, f"Antes: {self.before['antes_datos_correctos']} %")

    def _update_card(self) -> Card:
        """Cada cuántos días llega información nueva."""
        days = self._days_with_data(self.loads)
        gaps = [(after - day).days for day, after in zip(days, days[1:], strict=False)]
        value = average(gaps)
        note = f"Antes: {plural(self.before['antes_dias_actualizar'], 'día', 'días')}"
        text = "" if value is None else number(value, 1)
        return Card("Días para actualizar los indicadores", text, note)

    def _delay_card(self) -> Card:
        """Desde que se da clic en Ejecutar hasta que termina todo el Excel."""
        timed = [load for load in self.loads if load.started_at and load.processed_at]
        delays = [
            max(load.processed_at for load in loads) - min(load.started_at for load in loads)
            for loads in group_by(timed, lambda load: load.file_id).values()
        ]
        value = average(delay.total_seconds() / 60 for delay in delays)
        note = f"Antes: {plural(self.before['antes_horas_demora'], 'hora', 'horas')}"
        text = "" if value is None else minutes_text(value)
        return Card("Tiempo de demora de la consolidación", text, note)

    @staticmethod
    def _days_with_data(loads: list[LoadFact]) -> list[date]:
        return sorted({load.day for load in loads if load.valid})

    def _compared(self, title: str, before: int, values: dict[int, float], decimals=0, unit="") -> Chart:
        """Columnas por mes con una primera columna gris de cómo era antes."""
        rows = monthly(values, continuous=self.continuous)
        points = [point(*row, decimals, unit) for row in rows]
        if points:
            points.insert(0, point("Antes", before, decimals, unit, tone=BEFORE))
        return Chart(title, "columns", points, unit, series=SERIES)

    def _wait_chart(self) -> Chart:
        waits = defaultdict(list)
        for load, days in self.waits.items():
            if days is not None:
                waits[load.month].append(days)
        values = {month: average(days) for month, days in waits.items()}
        return self._compared("Días de espera de la información", self.before["antes_dias_espera"], values, 1)

    def _rejected_chart(self) -> Chart:
        months = group_by(self.first, lambda load: load.month)
        values = {
            month: 100 * sum(load.rejected for load in loads) / sum(load.total for load in loads)
            for month, loads in months.items()
        }
        before = self.before["antes_registros_rechazados"]
        return self._compared("% de registros rechazados", before, values, unit="%")

    def _deliveries_chart(self) -> Chart:
        months = group_by(self.deliveries, lambda item: item.month)
        values = {
            month: percent((sum(item.status == ON_TIME for item in items), len(items)))
            for month, items in months.items()
        }
        rows = monthly(values, continuous=self.continuous)
        return Chart("% de entregas a tiempo", "columns", [point(*row, unit="%") for row in rows], "%")

    def _weekday_chart(self) -> Chart:
        """Promedio de plantas por día de la semana; con una sola planta, cuántas veces envió."""
        visits = {(load.day, load.plant_id) for load in self.loads if load.valid}
        weeks = {day.isocalendar()[:2] for day, _ in visits}
        totals = Counter(day.weekday() for day, _ in visits)
        shown = [day for day in range(7) if day < 5 or totals[day]] if visits else []
        if self.single_plant:
            title = "Veces que la planta envió su información, por día"
            points = [point(WEEKDAYS[day], totals[day]) for day in shown]
        else:
            title = "Plantas que envían su información cada día de la semana (promedio)"
            points = [point(WEEKDAYS[day], totals[day] / len(weeks), 1) for day in shown]
        return Chart(title, "bars", points)
