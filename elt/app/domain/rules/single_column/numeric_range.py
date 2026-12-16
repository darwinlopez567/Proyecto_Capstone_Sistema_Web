import pandas as pd

from app.domain.rules.base import InvalidRuleConfigError, Rule
from app.domain.rules.registry import registry
from app.domain.values import to_number


@registry.register
class NumericRangeRule(Rule):
    """El número debe estar entre un mínimo y un máximo (se puede dar solo uno)."""

    code = "rango"
    description = "Rango numérico (mínimo y/o máximo)"
    parameters = {"minimo": "valor mínimo permitido", "maximo": "valor máximo permitido"}

    def check_config(self) -> None:
        super().check_config()
        low, high = self.params.get("minimo"), self.params.get("maximo")
        if low is None and high is None:
            raise InvalidRuleConfigError("La regla 'rango' necesita un mínimo o un máximo")
        if low is not None and high is not None and float(low) > float(high):
            raise InvalidRuleConfigError("El mínimo no puede ser mayor que el máximo")

    def _limits_text(self) -> str:
        low, high = self.params.get("minimo"), self.params.get("maximo")
        if low is not None and high is not None:
            return f"entre {low} y {high}"
        return f"mayor o igual a {low}" if low is not None else f"menor o igual a {high}"

    def validar(self, data: pd.DataFrame) -> list:
        low, high = self.params.get("minimo"), self.params.get("maximo")
        violations = []
        for column in self.config.columns:
            for row, value in self.filled_cells(data, column):
                number = to_number(value)
                if number is None:
                    continue  # lo informa la regla de tipo de dato
                if (low is not None and number < float(low)) or (high is not None and number > float(high)):
                    violations.append(
                        self.violation(
                            row,
                            column,
                            value,
                            f"{value} está fuera del rango permitido",
                            f"El valor debe estar {self._limits_text()}",
                        )
                    )
        return violations
