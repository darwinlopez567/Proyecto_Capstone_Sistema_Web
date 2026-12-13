import pandas as pd

from app.domain.rules.base import ROW_NUMBER, Rule
from app.domain.rules.registry import registry
from app.domain.values import normalize_compliance


@registry.register
class ComplianceValueRule(Rule):
    """El cumplimiento debe ser C, NC o N/A (acepta variantes como 'cumple ')."""

    code = "valor_cumplimiento"
    description = "Valor de cumplimiento C, NC o N/A"

    def validar(self, data: pd.DataFrame) -> list:
        violations = []
        for column in self.config.columns:
            for row, value in zip(data[ROW_NUMBER], data[column], strict=True):
                if normalize_compliance(value) is None:
                    violations.append(
                        self.violation(
                            row,
                            column,
                            value,
                            f"'{value}' no es un cumplimiento válido",
                            "Escriba C, NC o N/A",
                        )
                    )
        return violations
