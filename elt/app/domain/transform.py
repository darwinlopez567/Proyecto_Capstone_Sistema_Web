# Transformación al esquema depurado (la "T" de ELT).

import math
from dataclasses import dataclass, field
from datetime import date

import pandas as pd

from app.domain.dates import parse_date
from app.domain.models import CategoryConfig, Severity, Violation
from app.domain.rules.base import ROW_NUMBER
from app.domain.values import COMPLIANCE_VALUE, clean_text, normalize_compliance, to_number

# Fechas que cubre el calendario de depurado.dim_fecha.
CALENDAR = (date(2015, 1, 1), date(2060, 12, 31))
# Límite de la columna DECIMAL(18,6) de depurado.hecho_indicador.
MAX_INDEX = 10**12


@dataclass(frozen=True)
class CleanRecord:
    """Una fila de depurado.hecho_resultado, con nombres que el repositorio convierte en ids."""

    row: int
    sample_date: date
    analysis_id: int
    compliance: str
    compliance_value: int | None
    result_text: str | None
    result_number: float | None
    business: str | None
    line: str | None
    sample_class: str | None
    product_code: str | None
    product_description: str | None
    sample_code: str | None
    lot: str | None
    analysis_date: date | None
    final_verdict: str | None


def _text(row: dict, column: str | None) -> str | None:
    if column is None:
        return None
    return clean_text(row.get(column)) or None


@dataclass(frozen=True)
class IndexRecord:
    """Una fila de depurado.hecho_indicador: el valor de un índice en una fecha."""

    row: int
    sample_date: date
    column: str
    value: float
    business: str | None
    line: str | None


@dataclass
class CleanData:
    """Lo que una carga guarda en depurado, según el tipo de su categoría."""

    results: list[CleanRecord] = field(default_factory=list)
    indexes: list[IndexRecord] = field(default_factory=list)


def to_long_format(data: pd.DataFrame, config: CategoryConfig) -> tuple[CleanData, list[Violation]]:
    """Convierte las filas válidas a formato largo; las que no se pueden convertir se rechazan."""
    date_column = config.column_by_role("FECHA_MUESTREO")
    clean, violations = CleanData(), []
    for row in data.to_dict("records"):
        sample_date = parse_date(row.get(date_column)) if date_column else None
        if sample_date is None or not CALENDAR[0] <= sample_date <= CALENDAR[1]:
            violations.append(_date_error(row, config, sample_date))
        elif config.is_indicator:
            errors = _index_errors(row, config)
            violations += errors
            if not errors:
                clean.indexes.extend(_index_records(row, config, sample_date))
        else:
            clean.results.extend(_row_records(row, config, sample_date))
    return clean, violations


def _date_error(row: dict, config: CategoryConfig, sample_date: date | None) -> Violation:
    column = config.column_by_role("FECHA_MUESTREO")
    if sample_date is None:
        reason = f"La {config.date_label} no es una fecha válida"
    else:
        reason = f"El año {sample_date.year} de la {config.date_label} no es válido"
    return Violation(
        int(row[ROW_NUMBER]), column, Severity.ERROR, reason, _text(row, column), "Use el formato dd/mm/aaaa"
    )


def _index_value(row: dict, column: str) -> float | None:
    """Valor del índice; None si la celda está vacía o no es un número que se pueda guardar."""
    value = to_number(row.get(column))
    return value if value is not None and math.isfinite(value) and abs(value) < MAX_INDEX else None


def _index_errors(row: dict, config: CategoryConfig) -> list[Violation]:
    return [
        Violation(
            int(row[ROW_NUMBER]),
            column,
            Severity.ERROR,
            "El índice no es un número válido",
            _text(row, column),
            "Escriba solo el número, por ejemplo 0,95",
        )
        for column in config.index_columns
        if _text(row, column) not in (None, "-") and _index_value(row, column) is None
    ]


def _index_records(row: dict, config: CategoryConfig, sample_date: date) -> list[IndexRecord]:
    return [
        IndexRecord(
            row=int(row[ROW_NUMBER]),
            sample_date=sample_date,
            column=column,
            value=value,
            business=_text(row, config.column_by_role("NEGOCIO")),
            line=_text(row, config.column_by_role("LINEA")),
        )
        for column in config.index_columns
        if (value := _index_value(row, column)) is not None
    ]


def _row_records(row: dict, config: CategoryConfig, sample_date: date) -> list[CleanRecord]:
    role = config.column_by_role
    verdict = normalize_compliance(row.get(role("DICTAMEN_FINAL"))) if role("DICTAMEN_FINAL") else None
    analysis_date = parse_date(row.get(role("FECHA_ANALISIS"))) if role("FECHA_ANALISIS") else None
    records = []
    for analysis in config.analyses:
        if analysis.compliance_column is None or analysis.compliance_column not in row:
            continue
        compliance = normalize_compliance(row[analysis.compliance_column]) or "NA"
        result = _text(row, analysis.result_column)
        if result is None and compliance == "NA":
            continue  # análisis no realizado en esta muestra
        records.append(
            CleanRecord(
                row=int(row[ROW_NUMBER]),
                sample_date=sample_date,
                analysis_id=analysis.analysis_id,
                compliance=compliance,
                compliance_value=COMPLIANCE_VALUE[compliance],
                result_text=result,
                result_number=to_number(result) if result else None,
                business=_text(row, role("NEGOCIO")),
                line=_text(row, role("LINEA")),
                sample_class=_text(row, role("CLASE_MUESTRA")),
                product_code=_text(row, role("PRODUCTO_CODIGO")),
                product_description=_text(row, role("PRODUCTO_DESCRIPCION")),
                sample_code=_text(row, role("CODIGO_MUESTRA")),
                lot=_text(row, role("LOTE")),
                analysis_date=analysis_date,
                final_verdict=verdict if verdict in ("C", "NC") else None,
            )
        )
    return records
