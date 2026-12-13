import pandas as pd

from app.domain.rules.base import ROW_NUMBER, Rule
from app.domain.rules.registry import registry
from app.domain.values import is_blank


@registry.register
class RequiredRule(Rule):
    """La columna no puede estar vacía."""

    code = "obligatorio"
    description = "Campo obligatorio"

    def validar(self, data: pd.DataFrame) -> list:
        violations = []
        for column in self.config.columns:
            for row, value in zip(data[ROW_NUMBER], data[column], strict=True):
                if is_blank(value):
                    violations.append(
                        self.violation(
                            row,
                            column,
                            value,
                            f"La columna '{column}' está vacía",
                            "Complete el valor de la celda",
                        )
                    )
        return violations
