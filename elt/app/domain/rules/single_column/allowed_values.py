import pandas as pd

from app.domain.rules.base import Rule
from app.domain.rules.registry import registry
from app.domain.values import clean_text


@registry.register
class AllowedValuesRule(Rule):
    """El valor debe estar en una lista de valores permitidos."""

    code = "lista_permitida"
    description = "Lista de valores permitidos"
    parameters = {
        "valores": "lista de valores aceptados",
        "distinguir_mayusculas": "true o false (por defecto false)",
    }
    required_parameters = ("valores",)

    def _key(self, value) -> str:
        text = clean_text(value)
        return text if self.params.get("distinguir_mayusculas") else text.casefold()

    def validar(self, data: pd.DataFrame) -> list:
        allowed = {self._key(v) for v in self.params["valores"]}
        shown = ", ".join(str(v) for v in self.params["valores"][:10])
        violations = []
        for column in self.config.columns:
            for row, value in self.filled_cells(data, column):
                if self._key(value) not in allowed:
                    violations.append(
                        self.violation(
                            row,
                            column,
                            value,
                            f"'{value}' no está en la lista permitida",
                            f"Use uno de: {shown}",
                        )
                    )
        return violations
