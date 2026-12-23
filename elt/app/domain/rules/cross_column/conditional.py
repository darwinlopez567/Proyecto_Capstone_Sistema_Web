import pandas as pd

from app.domain.rules.base import CROSS_COLUMN, ROW_NUMBER, InvalidRuleConfigError, MissingColumns, Rule
from app.domain.rules.operators import CONDITIONS, condition_text, meets
from app.domain.rules.registry import registry


@registry.register
class ConditionalRule(Rule):
    """Si la columna A cumple una condición, entonces la columna B debe cumplir otra."""

    code = "condicional"
    description = "Condicional: si la columna A..., entonces la columna B..."
    missing_columns = MissingColumns.SKIP_RULE
    stage = CROSS_COLUMN
    parameters = {
        "si_condicion": "condición sobre la primera columna: " + ", ".join(CONDITIONS),
        "si_valor": "valor o lista de valores de la condición",
        "entonces_condicion": "condición que debe cumplir la segunda columna",
        "entonces_valor": "valor o lista de valores esperados",
    }
    required_parameters = ("si_condicion", "entonces_condicion")
    min_columns = 2
    max_columns = 2

    def check_config(self) -> None:
        super().check_config()
        for key in ("si_condicion", "entonces_condicion"):
            if self.params[key] not in CONDITIONS:
                raise InvalidRuleConfigError(f"Condición no válida: {self.params[key]}")

    def validar(self, data: pd.DataFrame) -> list:
        first, second = self.config.columns
        when, when_value = self.params["si_condicion"], self.params.get("si_valor")
        then, then_value = self.params["entonces_condicion"], self.params.get("entonces_valor")
        expected = condition_text(then, then_value)
        violations = []
        for row, a, b in zip(data[ROW_NUMBER], data[first], data[second], strict=True):
            if meets(a, when, when_value) and not meets(b, then, then_value):
                violations.append(
                    self.violation(
                        row,
                        second,
                        b,
                        f"Si '{first}' es {condition_text(when, when_value)}, '{second}' debe ser {expected}",
                        f"Corrija '{second}' para que sea {expected}",
                    )
                )
        return violations
