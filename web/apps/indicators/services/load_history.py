# Lee la historia de las cargas: cuál fue la primera de cada periodo y cuándo quedó sin errores.

from collections import defaultdict
from collections.abc import Iterable
from datetime import timedelta

from apps.indicators.repositories.loads import LoadFact

DAY = timedelta(days=1)


def average(values: Iterable[float]) -> float | None:
    values = list(values)
    return sum(values) / len(values) if values else None


class LoadHistory:
    def __init__(self, loads: list[LoadFact]):
        self.loads = loads
        self._groups: dict[tuple, list[LoadFact]] = defaultdict(list)
        for load in loads:
            self._groups[load.plant_id, load.category_id, load.is_historic].append(load)
        self.first_loads = [load for group in self._groups.values() for load in self._first(group)]

    @staticmethod
    def _first(group: list[LoadFact]) -> list[LoadFact]:
        """La primera carga de cada periodo: las que vuelven a traer esas fechas son correcciones."""
        if group[0].is_historic:
            return group[:1]
        first: list[LoadFact] = []
        for position, load in enumerate(group):
            if not any(old.start <= load.end and load.start <= old.end for old in group[:position]):
                first.append(load)
        return first

    def days_until_clean(self, load: LoadFact) -> float | None:
        """Días desde que la planta cargó hasta tener todo el periodo sin errores; None si falta corregir."""
        group = self._groups[load.plant_id, load.category_id, load.is_historic]
        for later in group[group.index(load) :]:
            if later.rejected == 0 and later.start <= load.start and later.end >= load.end:
                finished = later.processed_at or later.created_at
                return max((finished - load.created_at) / DAY, 0)
        return None
