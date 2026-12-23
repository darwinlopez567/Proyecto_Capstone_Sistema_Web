import pandas as pd

from app.domain.rules.base import CROSS_COLUMN, ROW_NUMBER, InvalidRuleConfigError, MissingColumns, Rule
from app.domain.rules.operators import OPERATOR_TEXT, OPERATORS, compare, convert
from app.domain.rules.registry import registry

KINDS = ("numero", "fecha", "texto")


@registry.register
class ComparisonRule(Rule):
    """Compara dos columnas de la misma fila, por ejemplo fecha de análisis >= fecha de muestreo."""

    code = "comparacion"
    description = "Comparación entre dos columnas"
    missing_columns = MissingColumns.SKIP_RULE
    stage = CROSS_COLUMN
    parameters = {"operador": "=, !=, >, >=, < o <=", "tipo": "numero, fecha o texto"}
    required_parameters = ("operador", "tipo")
    min_columns = 2
    max_columns = 2

    def check_config(self) -> None:
        super().check_config()
        if self.params["operador"] not in OPERATORS:
            raise InvalidRuleConfigError(f"Operador no válido: {self.params['operador']}")
        if self.params["tipo"] not in KINDS:
            raise InvalidRuleConfigError(f"Tipo de comparación no válido: {self.params['tipo']}")

    def validar(self, data: pd.DataFrame) -> list:
        first, second = self.config.columns
        op, kind = self.params["operador"], self.params["tipo"]
        relation = f"'{first}' debe ser {OPERATOR_TEXT[op]} '{second}'"
        violations = []
        for row, a, b in zip(data[ROW_NUMBER], data[first], data[second], strict=True):
            left, right = convert(a, kind), convert(b, kind)
            if left is None or right is None:
                continue  # celdas vacías o mal escritas las informan otras reglas
            if not compare(left, op, right):
                violations.append(
                    self.violation(
                        row, first, a, f"{relation} ({a} frente a {b})", f"Revise {first} y {second}"
                    )
                )
        return violations
