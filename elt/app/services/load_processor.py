# Orquesta la ejecución de las cargas de un archivo: leer, validar y guardar (HU-17).

import logging
from collections.abc import Callable
from datetime import date, datetime

import pandas as pd

from app.domain.dates import parse_date
from app.domain.models import CategoryConfig, Severity, StructureNotReadyError, Violation
from app.domain.rules.base import ROW_NUMBER
from app.domain.selection import fold
from app.domain.transform import CleanRecord, to_long_format
from app.domain.validation import ValidationEngine
from app.domain.values import clean_text, without_no_data
from app.repositories.interfaces import LoadInfo, LoadResult, RawRow, UnitOfWork
from app.services.error_report import build_error_report
from app.services.excel_reader import ExcelReader
from app.services.file_checker import FileCheck, FileInspection, Notice, inspect

logger = logging.getLogger(__name__)
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
FAILED_MESSAGE = (
    "Ocurrió un error interno. No se guardó nada de esta carga y los datos anteriores no cambiaron."
)
INTERRUPTED_MESSAGE = "El servicio se reinició durante la ejecución. No se guardó nada; vuelva a intentarlo."


class LoadProcessor:
    def __init__(self, uow_factory: Callable[[], UnitOfWork], reader: ExcelReader, engine: ValidationEngine):
        self._uow_factory = uow_factory
        self._reader = reader
        self._engine = engine

    def claim(self, file_id: int) -> list[LoadInfo]:
        """Marca las cargas del archivo como en proceso; vacío si ya se estaban ejecutando."""
        with self._uow_factory() as uow:
            return uow.loads.claim(file_id)

    def recover_interrupted(self) -> None:
        """Al arrancar no puede haber cargas en proceso: las que quedaron así se interrumpieron."""
        with self._uow_factory() as uow:
            uow.loads.fail_processing(INTERRUPTED_MESSAGE)

    def process(self, loads: list[LoadInfo]) -> None:
        """Ejecuta las cargas de un mismo archivo; el Excel se lee una sola vez."""
        try:
            self._progress(loads, 5, "Leyendo el archivo")
            with self._uow_factory() as uow:
                config = uow.config.category_config(loads[0].category_id)
                name, content = uow.files.get(loads[0].file_id)
            inspection = inspect(self._reader, content, config, loads)
        except StructureNotReadyError as error:
            self._reject(loads, FileCheck(errors=[Notice(str(error))]))
            return
        except Exception:
            logger.exception("No se pudo leer el archivo %s", loads[0].file_id)
            self._finish_all(loads, LoadResult("FALLIDA", message=FAILED_MESSAGE))
            return
        if not inspection.check.can_run:
            self._reject(loads, inspection.check)
            return
        for position, load in enumerate(loads):
            self._run(load, config, inspection, name, position / len(loads), 1 / len(loads))

    def _run(
        self,
        load: LoadInfo,
        config: CategoryConfig,
        inspection: FileInspection,
        file_name: str,
        done: float,
        share: float,
    ) -> None:
        """Una carga se guarda completa o no se guarda; un fallo no afecta a las demás."""

        def progress(part: float, message: str) -> None:
            self._progress([load], round(20 + 80 * (done + share * part)), message)

        try:
            rows = inspection.selection.rows[load.load_id]
            if not rows:
                self._finish_all(
                    [load], LoadResult("NO_EJECUTADA", 0, message="No hay datos en estas fechas.")
                )
                return
            progress(0, "Revisando las reglas")
            raw = inspection.data[inspection.data[ROW_NUMBER].isin(rows)]
            data = without_no_data(raw)
            violations = self._engine.validate(data, config).violations
            violations += _wrong_plant(data, config, load, violations)
            valid = data[~data[ROW_NUMBER].isin(_rows_with_errors(violations))]
            records, transform_errors = to_long_format(valid, config)
            violations += transform_errors
            progress(0.5, "Guardando los datos")
            self._save(load, config, file_name, raw, records, violations)
        except Exception:
            logger.exception("Falló la ejecución de la carga %s", load.load_id)
            self._finish_all([load], LoadResult("FALLIDA", message=FAILED_MESSAGE))

    def _save(
        self,
        load: LoadInfo,
        config: CategoryConfig,
        file_name: str,
        raw: pd.DataFrame,
        records: list[CleanRecord],
        violations: list[Violation],
    ) -> None:
        rejected = _rows_with_errors(violations)
        rows = _raw_rows(raw, config, rejected)
        valid_rows = {row.number for row in rows if row.is_valid}
        warnings = {v.row for v in violations if v.severity == Severity.WARNING} & valid_rows
        result = LoadResult(
            status="CON_ERRORES" if rejected else "VALIDADA",
            total_rows=len(rows),
            valid_rows=len(valid_rows),
            rejected_rows=len(rejected),
            warning_rows=len(warnings),
            structure_version_id=config.structure_version_id,
            rule_version_id=config.rule_version_id,
        )
        report = build_error_report(violations) if violations else None
        with self._uow_factory() as uow:
            uow.loads.wait_turn()
            uow.raw.save_violations(load.load_id, violations)
            if report:
                result.error_file_id = uow.files.save(f"Errores_{file_name}", report, XLSX)
            if valid_rows:
                start, end = _period(load, rows)
                result.is_current, result.period_start, result.period_end = True, start, end
                uow.raw.save_rows(load.load_id, rows)
                uow.clean.save_records(load, records)
                # Al final, para bloquear las cargas anteriores el menor tiempo posible.
                result.replaced_load_id = uow.loads.replace_previous(load, start, end)
            else:
                result.status = "NO_EJECUTADA"
                result.message = (
                    "Todas las filas tienen errores. No se cargó nada y los datos anteriores siguen vigentes."
                )
            uow.loads.finish(load.load_id, result)
            uow.audit.log(load.user_id, "procesar_carga", str(load.load_id), _summary(result))

    def _progress(self, loads: list[LoadInfo], percent: int, message: str) -> None:
        with self._uow_factory() as uow:
            uow.loads.set_progress([load.load_id for load in loads], percent, message)

    def _reject(self, loads: list[LoadInfo], check: FileCheck) -> None:
        reasons = " ".join(f"{e.title}. {e.detail} {', '.join(e.items)}".strip() for e in check.errors)
        self._finish_all(loads, LoadResult("NO_EJECUTADA", message=reasons[:1000]))

    def _finish_all(self, loads: list[LoadInfo], result: LoadResult) -> None:
        with self._uow_factory() as uow:
            for load in loads:
                uow.loads.finish(load.load_id, result)
                uow.audit.log(load.user_id, "procesar_carga", str(load.load_id), _summary(result))


def _rows_with_errors(violations: list[Violation]) -> set[int]:
    return {v.row for v in violations if v.severity == Severity.ERROR and v.row is not None}


def _wrong_plant(
    data: pd.DataFrame, config: CategoryConfig, load: LoadInfo, violations: list[Violation]
) -> list[Violation]:
    """Filas cuya planta no se reconoce, si ninguna regla configurada las marcó."""
    column = config.column_by_role("PLANTA")
    reported = {v.row for v in violations if v.column == column and v.severity == Severity.ERROR}
    return [
        Violation(
            int(row),
            column,
            Severity.ERROR,
            "La planta no es la de la carga",
            clean_text(value) or None,
            f"Escriba {load.plant_name}",
        )
        for row, value in zip(data[ROW_NUMBER], data[column], strict=True)
        if row not in reported and fold(value) != fold(load.plant_name)
    ]


def _raw_value(value):
    if value is None or value is pd.NaT or (isinstance(value, float) and pd.isna(value)):
        return None
    return value.isoformat() if isinstance(value, (datetime, date)) else str(value)


def _raw_rows(data: pd.DataFrame, config: CategoryConfig, rejected: set[int]) -> list[RawRow]:
    """Filas tal como llegaron, solo con las columnas de la estructura."""
    columns = [c.name for c in config.columns if c.name in data.columns]
    dates = data[config.column_by_role("FECHA_MUESTREO")]
    values = data[columns].itertuples(index=False, name=None)
    return [
        RawRow(
            number=int(number),
            data={column: _raw_value(value) for column, value in zip(columns, row, strict=True)},
            sample_date=parse_date(day),
            is_valid=number not in rejected,
        )
        for number, day, row in zip(data[ROW_NUMBER], dates, values, strict=True)
    ]


def _period(load: LoadInfo, rows: list[RawRow]) -> tuple[date, date]:
    """Fechas que la carga reemplaza; un histórico cubre las de sus filas válidas."""
    if load.period_start is not None:
        return load.period_start, load.period_end
    dates = [row.sample_date for row in rows if row.is_valid]
    return min(dates), max(dates)


def _summary(result: LoadResult) -> str:
    if result.total_rows:
        return f"{result.status}: {result.valid_rows} de {result.total_rows} filas guardadas"
    return result.status
