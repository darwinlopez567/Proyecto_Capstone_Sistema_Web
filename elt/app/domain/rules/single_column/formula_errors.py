import pandas as pd

from app.domain.rules.base import Rule
from app.domain.rules.registry import registry
from app.domain.values import clean_text

# Errores de fórmula de Excel, en inglés (como se guardan en el archivo) y en español.
FORMULA_ERRORS = {
    "#N/A",
    "#N/D",
    "#DIV/0!",
    "#¡DIV/0!",
    "#REF!",
    "#¡REF!",
    "#VALUE!",
    "#¡VALOR!",
    "#NAME?",
    "#¿NOMBRE?",
    "#NUM!",
    "#¡NUM!",
    "#NULL!",
    "#¡NULO!",
    "#SPILL!",
    "#¡DESBORDAMIENTO!",
    "#CALC!",
    "#¡CALC!",
    "#GETTING_DATA",
}


def formula_error(value) -> str | None:
    text = clean_text(value).upper()
    return text if text in FORMULA_ERRORS else None


@registry.register
class FormulaErrorRule(Rule):
    """Ninguna celda puede traer un error de fórmula de Excel (#N/A, #¡REF!, ...)."""

    code = "sin_errores_formula"
    description = "Sin errores de fórmula de Excel"

    def validar(self, data: pd.DataFrame) -> list:
        violations = []
        for column in self.config.columns:
            for row, value in self.filled_cells(data, column):
                error = formula_error(value)
                if error:
                    violations.append(
                        self.violation(
                            row,
                            column,
                            value,
                            f"La celda tiene un error de fórmula de Excel ({error})",
                            "Revise la fórmula en el Excel o escriba el valor correcto",
                        )
                    )
        return violations
