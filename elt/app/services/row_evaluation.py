# Validación y transformación de las filas de una carga; la comparten la ejecución y el reproceso.

from dataclasses import dataclass

import pandas as pd

from app.domain.models import CategoryConfig, Severity, Violation
from app.domain.rules.base import ROW_NUMBER
from app.domain.selection import fold
from app.domain.transform import CleanData, to_long_format
from app.domain.validation import ValidationEngine
from app.domain.values import clean_text, without_no_data


@dataclass
class Evaluation:
    violations: list[Violation]
    clean: CleanData

    @property
    def rejected(self) -> set[int]:
        return rows_with_errors(self.violations)


def rows_with_errors(violations: list[Violation]) -> set[int]:
    return {v.row for v in violations if v.severity == Severity.ERROR and v.row is not None}


def evaluate(
    engine: ValidationEngine, raw: pd.DataFrame, config: CategoryConfig, plant_name: str
) -> Evaluation:
    """Aplica las reglas a las filas tal como llegaron y convierte las válidas a formato largo."""
    data = without_no_data(raw)
    violations = engine.validate(data, config).violations
    violations += _wrong_plant(data, config, plant_name, violations)
    valid = data[~data[ROW_NUMBER].isin(rows_with_errors(violations))]
    clean, transform_errors = to_long_format(valid, config)
    return Evaluation(violations + transform_errors, clean)


def _wrong_plant(
    data: pd.DataFrame, config: CategoryConfig, plant_name: str, violations: list[Violation]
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
            f"Escriba {plant_name}",
        )
        for row, value in zip(data[ROW_NUMBER], data[column], strict=True)
        if row not in reported and fold(value) != fold(plant_name)
    ]
