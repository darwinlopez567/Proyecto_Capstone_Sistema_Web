"""Orquesta el procesamiento ELT de una carga.

E: lee el archivo guardado.  L: guarda cada fila tal como llegó en crudo.
T: valida con las reglas configuradas y pasa las filas válidas a depurado.
Si algo falla, la transacción se revierte completa y el archivo original se conserva.
"""

import json
import logging
from collections.abc import Callable
from datetime import date, datetime

import pandas as pd

from app.domain.models import Severity, Violation
from app.domain.rules.base import ROW_NUMBER
from app.domain.structure import canonical_headers, check_structure
from app.domain.transform import to_long_format
from app.domain.validation import ValidationEngine
from app.repositories.interfaces import LoadInfo, LoadResult, UnitOfWork
from app.services.error_report import build_error_report
from app.services.excel_reader import ExcelReader

logger = logging.getLogger(__name__)
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


class LoadProcessor:
    def __init__(self, uow_factory: Callable[[], UnitOfWork], reader: ExcelReader, engine: ValidationEngine):
        self._uow_factory = uow_factory
        self._reader = reader
        self._engine = engine

    def process(self, load_id: int) -> LoadResult:
        with self._uow_factory() as uow:
            load = uow.loads.get(load_id)
            uow.loads.set_status(load_id, "PROCESANDO")
        try:
            with self._uow_factory() as uow:
                result = self._run(uow, load)
                uow.loads.finish(load_id, result)
                uow.audit.log(load.user_id, "procesar_carga", str(load_id), result.status)
            return result
        except Exception as error:  # se revierte todo y se informa el fallo
            logger.exception("Falló el procesamiento de la carga %s", load_id)
            with self._uow_factory() as uow:
                uow.loads.set_status(load_id, "FALLIDA", f"Error interno: {error}"[:1000])
            return LoadResult(status="FALLIDA", message=str(error))

    def _run(self, uow: UnitOfWork, load: LoadInfo) -> LoadResult:
        config = uow.config.category_config(load.category_id)
        name, content = uow.files.get(load.file_id)
        data = self._reader.read(content, config.sheet_name, config.header_row)
        uow.raw.save_rows(load.load_id, _raw_rows(data))

        versions = {"structure_version_id": config.structure_version_id,
                    "rule_version_id": config.rule_version_id}
        headers = [c for c in data.columns if c != ROW_NUMBER]
        structure = check_structure(headers, config)
        if not structure.ok:
            return LoadResult(status="NO_EJECUTADA", total_rows=len(data), message=structure.summary(), **versions)

        data = data.rename(columns=canonical_headers(headers, config))
        report = self._engine.validate(data, config)
        valid = data[~data[ROW_NUMBER].isin(report.rows_with_errors())]
        records, transform_errors = to_long_format(valid, config)
        violations = report.violations + transform_errors

        rejected = {v.row for v in violations if v.severity == Severity.ERROR and v.row is not None}
        valid_rows = set(data[ROW_NUMBER]) - rejected
        uow.raw.save_violations(load.load_id, violations)
        uow.raw.mark_valid_rows(load.load_id, valid_rows)
        uow.clean.save_records(load, [r for r in records if r.row in valid_rows])

        error_file_id = None
        if violations:
            error_file_id = uow.files.save(f"Errores_{name}", build_error_report(violations), XLSX)
        warnings = {v.row for v in violations if v.severity == Severity.WARNING} & valid_rows
        return LoadResult(
            status="CON_ERRORES" if rejected else "VALIDADA",
            total_rows=len(data),
            valid_rows=len(valid_rows),
            rejected_rows=len(rejected),
            warning_rows=len(warnings),
            error_file_id=error_file_id,
            **versions,
        )


def _raw_value(value):
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return None
    if isinstance(value, (datetime, date, pd.Timestamp)):
        return value.isoformat()
    return str(value)


def _raw_rows(data: pd.DataFrame) -> list[tuple[int, dict]]:
    columns = [c for c in data.columns if c != ROW_NUMBER]
    return [
        (int(row[ROW_NUMBER]), {c: _raw_value(row[c]) for c in columns})
        for _, row in data.iterrows()
    ]


def raw_json(values: dict) -> str:
    return json.dumps(values, ensure_ascii=False)


__all__ = ["LoadProcessor", "Violation", "raw_json"]
