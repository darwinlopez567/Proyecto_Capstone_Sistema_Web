# Transformación al esquema depurado (la "T" de ELT).

from dataclasses import dataclass
from datetime import date

import pandas as pd

from app.domain.dates import parse_date
from app.domain.models import CategoryConfig, Severity, Violation
from app.domain.rules.base import ROW_NUMBER
from app.domain.values import COMPLIANCE_VALUE, clean_text, normalize_compliance, to_number

# Fechas que cubre el calendario de depurado.dim_fecha.
CALENDAR = (date(2015, 1, 1), date(2060, 12, 31))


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


def to_long_format(data: pd.DataFrame, config: CategoryConfig) -> tuple[list[CleanRecord], list[Violation]]:
    """Convierte las filas válidas a formato largo; las filas sin fecha válida se rechazan."""
    date_column = config.column_by_role("FECHA_MUESTREO")
    records, violations = [], []
    for row in data.to_dict("records"):
        sample_date = parse_date(row.get(date_column)) if date_column else None
        in_calendar = sample_date is not None and CALENDAR[0] <= sample_date <= CALENDAR[1]
        if not in_calendar:
            violations.append(
                Violation(
                    int(row[ROW_NUMBER]),
                    date_column,
                    Severity.ERROR,
                    "La fecha de muestreo no es una fecha válida"
                    if sample_date is None
                    else f"El año {sample_date.year} de la fecha de muestreo no es válido",
                    _text(row, date_column),
                    "Use el formato dd/mm/aaaa",
                )
            )
            continue
        records.extend(_row_records(row, config, sample_date))
    return records, violations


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
