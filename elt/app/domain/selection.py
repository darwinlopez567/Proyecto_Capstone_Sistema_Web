# Reparto de las filas del Excel entre las cargas de un archivo, según su planta y su fecha de muestreo.

import difflib
import unicodedata
from collections import Counter
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from app.domain.dates import parse_date
from app.domain.models import CategoryConfig
from app.domain.rules.base import ROW_NUMBER
from app.domain.values import clean_text


@dataclass(frozen=True)
class LoadScope:
    """Lo que una carga pide del archivo: una planta y un rango de fechas (vacío = todo el archivo)."""

    load_id: int
    plant: str
    start: date | None = None
    end: date | None = None

    def covers(self, day: date) -> bool:
        return self.start is None or self.start <= day <= self.end


@dataclass
class Selection:
    rows: dict[int, list[int]]  # carga → números de fila del Excel
    review: set[int] = field(default_factory=set)  # planta o fecha que no se reconoce
    plants: Counter = field(default_factory=Counter)  # plantas que trae el archivo
    recognized: int = 0  # filas de las plantas de la carga, de cualquier fecha
    other_plants: Counter = field(default_factory=Counter)
    out_of_range: int = 0
    blank: int = 0
    first_date: date | None = None
    last_date: date | None = None

    @property
    def selected(self) -> int:
        return sum(len(rows) for rows in self.rows.values())


def fold(value) -> str:
    """Texto comparable: sin mayúsculas, tildes ni espacios de más."""
    text = unicodedata.normalize("NFD", clean_text(value).casefold())
    return "".join(char for char in text if not unicodedata.combining(char))


def select_rows(
    data: pd.DataFrame, config: CategoryConfig, scopes: list[LoadScope], known_plants: Iterable[str]
) -> Selection:
    """Asigna cada fila a su carga; las de otras plantas o fechas solo se cuentan."""
    selector = _Selector(scopes, known_plants)
    id_column = config.column_by_role("ID_MUESTRA")
    ids = data[id_column] if id_column in data else [None] * len(data)
    plants = data[config.column_by_role("PLANTA")]
    dates = data[config.column_by_role("FECHA_MUESTREO")]
    for row, sample, plant, day in zip(data[ROW_NUMBER], ids, plants, dates, strict=True):
        if clean_text(sample) or clean_text(plant) or clean_text(day):
            selector.add(int(row), clean_text(plant), parse_date(day))
        else:
            selector.result.blank += 1
    return selector.result


class _Selector:
    """Una fila con la planta o la fecha mal escritas no se descarta en silencio: entra en la
    primera carga posible para que la validación la marque como error."""

    def __init__(self, scopes: list[LoadScope], known_plants: Iterable[str]):
        self.result = Selection(rows={scope.load_id: [] for scope in scopes})
        self._catalog = {fold(name) for name in known_plants}
        self._by_plant: dict[str, list[LoadScope]] = {}
        for scope in scopes:
            self._by_plant.setdefault(fold(scope.plant), []).append(scope)

    def add(self, row: int, plant: str, day: date | None) -> None:
        self._count(plant, day)
        key = fold(plant)
        known = key in self._by_plant
        if known:
            self.result.recognized += 1
        elif key in self._catalog:
            self.result.other_plants[plant] += 1
            return
        candidates = self._by_plant[key if known else self._closest(key)]
        if day is not None:
            candidates = [scope for scope in candidates if scope.covers(day)]
        if not candidates:
            self.result.out_of_range += 1
            return
        if day is None or not known:
            self.result.review.add(row)
        self.result.rows[candidates[0].load_id].append(row)

    def _count(self, plant: str, day: date | None) -> None:
        if plant:
            self.result.plants[plant] += 1
        if day is not None:
            self.result.first_date = min(self.result.first_date or day, day)
            self.result.last_date = max(self.result.last_date or day, day)

    def _closest(self, key: str) -> str:
        close = difflib.get_close_matches(key, self._by_plant, n=1)
        return close[0] if close else next(iter(self._by_plant))
