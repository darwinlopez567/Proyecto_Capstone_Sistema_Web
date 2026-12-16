import pandas as pd

from app.domain.dates import parse_date
from app.domain.rules.base import InvalidRuleConfigError, Rule
from app.domain.rules.registry import registry
from app.domain.values import to_number

TYPES = {
    "NUMERO": ("un número", "Escriba solo números, por ejemplo 12,5"),
    "ENTERO": ("un número entero", "Escriba un número sin decimales"),
    "FECHA": ("una fecha", "Use el formato dd/mm/aaaa"),
    "TEXTO": ("un texto", "Escriba un texto, no solo números"),
}


def _matches(value, kind: str) -> bool:
    if kind == "NUMERO":
        return to_number(value) is not None
    if kind == "ENTERO":
        number = to_number(value)
        return number is not None and number.is_integer()
    if kind == "FECHA":
        return parse_date(value) is not None
    return to_number(value) is None


@registry.register
class DataTypeRule(Rule):
    """El valor debe ser del tipo indicado: número, entero, fecha o texto."""

    code = "tipo_dato"
    description = "Tipo de dato (número, entero, fecha o texto)"
    parameters = {"tipo": "NUMERO, ENTERO, FECHA o TEXTO"}
    required_parameters = ("tipo",)

    def check_config(self) -> None:
        super().check_config()
        if self.params["tipo"] not in TYPES:
            raise InvalidRuleConfigError(f"Tipo de dato no válido: {self.params['tipo']}")

    def validar(self, data: pd.DataFrame) -> list:
        kind = self.params["tipo"]
        label, hint = TYPES[kind]
        violations = []
        for column in self.config.columns:
            for row, value in self.filled_cells(data, column):
                if not _matches(value, kind):
                    violations.append(self.violation(row, column, value, f"'{value}' no es {label}", hint))
        return violations
