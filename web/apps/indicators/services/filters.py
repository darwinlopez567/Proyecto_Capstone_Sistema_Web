# Filtros de las pestañas: cada lista muestra solo lo que tiene datos según lo elegido antes.

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from typing import NamedTuple

from .periods import FULL_NAMES
from .scope import Scope


class Point(NamedTuple):
    """Combinación que tiene datos."""

    plant_id: int
    month: int
    business_id: int | None = None
    line_id: int | None = None


@dataclass(frozen=True)
class Filter:
    name: str
    label: str
    options: list[tuple[int, str]]
    value: int | None = None
    all_label: str = "Todos"
    fixed: str = ""  # texto cuando el usuario no puede cambiarlo


class FilterBar:
    """Lee los filtros de la dirección. Un valor que no está en su lista se ignora."""

    def __init__(self, data: Mapping[str, str], scope: Scope, points: Iterable[Point]):
        self._data = data
        self._points = list(points)
        self.filters: list[Filter] = []
        self.plant_id = self._plant(scope)

    def _add(self, name: str, label: str, names: Mapping[int, str], key: Callable, all_label="Todos"):
        present = {key(point) for point in self._points}
        options = [(value, text) for value, text in names.items() if value in present]
        chosen = self._data.get(name, "")
        value = next((pk for pk, _ in options if str(pk) == chosen), None)
        self.filters.append(Filter(name, label, options, value, all_label))
        if value is not None:
            self._points = [point for point in self._points if key(point) == value]
        return value

    def _plant(self, scope: Scope) -> int | None:
        if scope.plant_ids is not None and len(scope.plants) == 1:
            [(plant_id, name)] = scope.plants.items()
            self.filters.append(Filter("plant", "Planta", [], plant_id, fixed=name))
            return plant_id
        names = dict(sorted(scope.plants.items(), key=lambda item: item[1]))
        return self._add("plant", "Planta", names, lambda point: point.plant_id, "Todas")

    def add_business(self, names: Mapping[int, str]) -> None:
        self.business_id = self._add("business", "Negocio", names, lambda point: point.business_id)

    def add_line(self, names: Mapping[int, str]) -> None:
        self.line_id = self._add("line", "Línea", names, lambda point: point.line_id, "Todas")

    def add_dates(self) -> None:
        years = sorted({point.month // 100 for point in self._points}, reverse=True)
        self.year = self._add("year", "Año", {year: str(year) for year in years}, lambda p: p.month // 100)
        months = dict(enumerate(FULL_NAMES, 1))
        self.month = self._add("month", "Mes", months, lambda point: point.month % 100)

    @property
    def months(self) -> list[int]:
        """Meses con datos que quedan con los filtros elegidos."""
        return sorted({point.month for point in self._points})

    def includes(self, plant_id: int, month: int) -> bool:
        return (
            self.plant_id in (None, plant_id)
            and self.year in (None, month // 100)
            and self.month in (None, month % 100)
        )
