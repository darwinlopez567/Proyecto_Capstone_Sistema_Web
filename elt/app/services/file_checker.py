# Verificación previa: revisa el archivo de una carga pendiente sin guardar nada (HU-16).

from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import date, datetime

import pandas as pd

from app.domain.models import CategoryConfig
from app.domain.rules.base import ROW_NUMBER
from app.domain.selection import LoadScope, Selection, fold, select_rows
from app.domain.structure import StructureResult, canonical_headers, check_structure
from app.domain.values import without_no_data
from app.repositories.interfaces import LoadInfo, UnitOfWork
from app.services.excel_reader import ExcelReader, ExcelReadError

PREVIEW_ROWS = 20


class PendingFileNotFoundError(LookupError):
    """El archivo no tiene cargas pendientes."""


@dataclass
class Notice:
    title: str
    detail: str = ""
    items: list[str] = field(default_factory=list)


@dataclass
class LoadCount:
    load_id: int
    plant: str
    start: date | None
    end: date | None
    rows: int


@dataclass
class PreviewRow:
    number: int
    review: bool
    values: list[str]


@dataclass
class FileCheck:
    errors: list[Notice] = field(default_factory=list)
    warnings: list[Notice] = field(default_factory=list)
    total_rows: int = 0
    selected_rows: int = 0
    out_of_range_rows: int = 0
    other_plant_rows: int = 0
    first_date: date | None = None
    last_date: date | None = None
    loads: list[LoadCount] = field(default_factory=list)
    preview_columns: list[str] = field(default_factory=list)
    preview: list[PreviewRow] = field(default_factory=list)

    @property
    def can_run(self) -> bool:
        return not self.errors


@dataclass
class FileInspection:
    """Lo que se sabe del archivo después de leerlo: su verificación y qué fila va a cada carga."""

    check: FileCheck
    data: pd.DataFrame | None = None
    selection: Selection | None = None


class FileChecker:
    def __init__(self, uow_factory: Callable[[], UnitOfWork], reader: ExcelReader):
        self._uow_factory = uow_factory
        self._reader = reader

    def check(self, file_id: int) -> FileCheck:
        with self._uow_factory() as uow:
            loads = uow.loads.pending_by_file(file_id)
            if not loads:
                raise PendingFileNotFoundError(file_id)
            config = uow.config.category_config(loads[0].category_id)
            _, content = uow.files.get(file_id)
        inspection = inspect(self._reader, content, config, loads)
        if inspection.check.can_run:
            _add_preview(inspection.check, inspection.data, config, inspection.selection)
        return inspection.check


KEY_ROLES = {"FECHA_MUESTREO": "Fecha de muestreo", "PLANTA": "Planta"}


def inspect(
    reader: ExcelReader, content: bytes, config: CategoryConfig, loads: list[LoadInfo]
) -> FileInspection:
    """Lee el archivo y comprueba columnas, planta y fechas; la ejecución repite estos controles."""
    try:
        data = reader.read(content, config.sheet_name, config.header_row)
    except ExcelReadError as error:
        return FileInspection(FileCheck(errors=[Notice("No se pudo leer el archivo", str(error))]))
    check = _check_columns(data, config)
    if check.errors:
        return FileInspection(check)
    headers = [c for c in data.columns if c != ROW_NUMBER]
    data = data.rename(columns=canonical_headers(headers, config))
    scopes = [LoadScope(x.load_id, x.plant_name, x.period_start, x.period_end) for x in loads]
    selection = select_rows(without_no_data(data), config, scopes, config.catalogs.get("PLANTA", []))
    _add_selection_notices(check, selection, scopes, config.date_label)
    check.total_rows -= selection.blank
    check.selected_rows = selection.selected
    check.out_of_range_rows = selection.out_of_range
    check.other_plant_rows = selection.other_plants.total()
    check.first_date, check.last_date = selection.first_date, selection.last_date
    check.loads = [
        LoadCount(s.load_id, s.plant, s.start, s.end, len(selection.rows[s.load_id])) for s in scopes
    ]
    return FileInspection(check, data, selection)


def _check_columns(data: pd.DataFrame, config: CategoryConfig) -> FileCheck:
    check = FileCheck(total_rows=len(data))
    labels = KEY_ROLES | {"FECHA_MUESTREO": config.date_label.capitalize()}
    undefined = [label for role, label in labels.items() if config.column_by_role(role) is None]
    if undefined:
        check.errors.append(
            Notice(
                "La estructura de la categoría está incompleta",
                "Pida al administrador que indique en Estructuras qué columna es la de:",
                undefined,
            )
        )
        return check
    headers = [c for c in data.columns if c != ROW_NUMBER]
    _add_structure_notices(check, check_structure(headers, config))
    if data.empty:
        check.errors.append(Notice("El archivo no tiene filas", "Solo trae los encabezados."))
    return check


def _add_structure_notices(result: FileCheck, structure: StructureResult) -> None:
    for column in structure.missing_required:
        similar = structure.suggestions.get(column)
        detail = "Es obligatoria. Agréguela al Excel con ese mismo nombre."
        if similar:
            detail = f"El Excel trae «{similar}», que se parece. Corrija el nombre de la columna."
        result.errors.append(Notice(f"Falta la columna {column}", detail))

    similar = [c for c in structure.missing_optional if c in structure.suggestions]
    if similar:
        result.warnings.append(
            Notice(
                "Hay columnas con el nombre distinto al de la estructura",
                "Si no corrige el nombre en el Excel, esos datos no se guardarán.",
                [f"«{structure.suggestions[c]}» debería llamarse «{c}»" for c in similar],
            )
        )
    absent = [c for c in structure.missing_optional if c not in structure.suggestions]
    if absent:
        result.warnings.append(
            Notice(
                "El Excel no trae estas columnas",
                "No son obligatorias: se puede ejecutar y no se revisarán sus reglas.",
                absent,
            )
        )
    extra = [c for c in structure.unexpected if c not in structure.suggestions.values()]
    if extra:
        result.warnings.append(
            Notice("Hay columnas que no son de esta categoría", "No se guardarán sus datos.", extra)
        )


def _add_selection_notices(
    result: FileCheck, selection: Selection, scopes: list[LoadScope], date_label: str
) -> None:
    plants = list(dict.fromkeys(scope.plant for scope in scopes))
    if not selection.recognized:
        found = [f"{name} ({_rows(total)})" for name, total in selection.plants.most_common(10)]
        result.errors.append(
            Notice(
                f"El archivo no es de {' ni de '.join(plants)}"
                if len(plants) <= 3
                else "El archivo no trae ninguna de las plantas elegidas",
                "Plantas que trae el Excel:" if found else "La columna de la planta está vacía.",
                found,
            )
        )
        return
    if not selection.selected:
        dates = f"El archivo no tiene ninguna {date_label} válida."
        if selection.first_date:
            dates = f"El Excel tiene datos del {_day(selection.first_date)} al {_day(selection.last_date)}."
        result.errors.append(Notice("No hay datos en las fechas elegidas", dates))
        return

    present = {fold(name) for name in selection.plants}
    absent = [plant for plant in plants if fold(plant) not in present]
    if absent:
        result.warnings.append(
            Notice(
                "Hay plantas que no vienen en el Excel",
                "Se cargan las demás. Los datos anteriores de estas plantas no cambian:",
                absent,
            )
        )
    empty = [s for s in scopes if not selection.rows[s.load_id] and s.plant not in absent]
    if empty:
        result.warnings.append(
            Notice(
                "Una parte de la carga no tiene datos",
                "No se ejecutará lo siguiente:",
                [_scope_text(scope) for scope in empty],
            )
        )
    if selection.other_plants:
        result.warnings.append(
            Notice(
                "El Excel trae filas de otras plantas",
                "No se cargarán, porque no están entre las plantas elegidas o no entregan esta categoría.",
                [f"{name} ({_rows(total)})" for name, total in selection.other_plants.most_common()],
            )
        )
    if selection.review:
        rows = sorted(selection.review)
        shown = ", ".join(str(row) for row in rows[:15]) + (", …" if len(rows) > 15 else "")
        result.warnings.append(
            Notice(
                f"{_rows(len(rows))} con la planta o la {date_label} mal escrita",
                f"Al ejecutar saldrán como error. Puede corregirlas antes en el Excel: {shown}.",
            )
        )


def _add_preview(result: FileCheck, data: pd.DataFrame, config: CategoryConfig, selection: Selection) -> None:
    numbers = sorted(row for rows in selection.rows.values() for row in rows)[:PREVIEW_ROWS]
    columns = [c.name for c in config.columns if c.name in data.columns]
    rows = data[data[ROW_NUMBER].isin(numbers)]
    result.preview_columns = columns
    result.preview = [
        PreviewRow(int(number), number in selection.review, [_shown(value) for value in values])
        for number, values in zip(
            rows[ROW_NUMBER], rows[columns].itertuples(index=False, name=None), strict=True
        )
    ]


def _shown(value) -> str:
    if value is None or value is pd.NaT or (isinstance(value, float) and pd.isna(value)):
        return ""
    return _day(value) if isinstance(value, (datetime, date)) else str(value)


def _scope_text(scope: LoadScope) -> str:
    if scope.start is None:
        return scope.plant
    return f"{scope.plant}, {_day(scope.start)} al {_day(scope.end)}"


def _day(value: date) -> str:
    return f"{value:%d/%m/%Y}"


def _rows(total: int) -> str:
    return "1 fila" if total == 1 else f"{total} filas"
