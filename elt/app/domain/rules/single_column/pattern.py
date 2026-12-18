import re

import pandas as pd

from app.domain.dates import parse_date
from app.domain.rules.base import InvalidRuleConfigError, Rule
from app.domain.rules.registry import registry
from app.domain.values import clean_text

# Formatos listos para que el administrador no tenga que escribir expresiones regulares.
PRESETS = {
    "codigo_sap": (r"\d{6,10}", "un código SAP de 6 a 10 dígitos"),
    "lote": (r"[A-Za-z0-9\-/]+", "un lote con letras, números, - o /"),
    "correo": (r"[^@\s]+@[^@\s]+\.[A-Za-z]{2,}", "un correo electrónico"),
}


@registry.register
class PatternRule(Rule):
    """El valor debe tener un formato: fecha, código o un patrón propio."""

    code = "formato"
    description = "Formato o patrón (fecha, código, patrón propio)"
    parameters = {
        "formato": "fecha, codigo_sap, lote, correo o patron",
        "patron": "expresión regular cuando formato es 'patron'",
        "ejemplo": "ejemplo de valor correcto para el mensaje",
    }
    required_parameters = ("formato",)

    def check_config(self) -> None:
        super().check_config()
        kind = self.params["formato"]
        if kind == "patron":
            try:
                re.compile(self.params.get("patron") or "")
            except re.error as error:
                raise InvalidRuleConfigError(f"El patrón no es válido: {error}") from error
            if not self.params.get("patron"):
                raise InvalidRuleConfigError("Falta el patrón")
        elif kind != "fecha" and kind not in PRESETS:
            raise InvalidRuleConfigError(f"Formato no válido: {kind}")

    def _checker(self):
        kind = self.params["formato"]
        if kind == "fecha":
            return (lambda value: parse_date(value) is not None), "una fecha dd/mm/aaaa"
        pattern, label = PRESETS.get(kind, (self.params.get("patron"), "el formato indicado"))
        regex = re.compile(pattern)
        return (lambda value: regex.fullmatch(clean_text(value)) is not None), label

    def validar(self, data: pd.DataFrame) -> list:
        matches, label = self._checker()
        example = self.params.get("ejemplo")
        hint = f"Escriba {label}" + (f", por ejemplo {example}" if example else "")
        violations = []
        for column in self.config.columns:
            for row, value in self.filled_cells(data, column):
                if not matches(value):
                    violations.append(self.violation(row, column, value, f"'{value}' no tiene {label}", hint))
        return violations
