import unicodedata

import pandas as pd

from app.domain.rules.base import Rule
from app.domain.rules.registry import registry
from app.domain.values import clean_text


def _has_strange_chars(text: str) -> bool:
    # Cc = caracteres de control, Cf = caracteres de formato invisibles; Zs distinto del espacio normal.
    for char in text:
        category = unicodedata.category(char)
        if category in ("Cc", "Cf") or (category == "Zs" and char != " "):
            return True
    return False


@registry.register
class InvisibleCharsRule(Rule):
    """Sin espacios invisibles, espacios de más ni caracteres raros."""

    code = "sin_caracteres_raros"
    description = "Sin espacios invisibles ni caracteres raros"

    def validar(self, data: pd.DataFrame) -> list:
        violations = []
        for column in self.config.columns:
            for row, value in self.filled_cells(data, column):
                if not isinstance(value, str):
                    continue
                if _has_strange_chars(value) or value != value.strip() or "  " in value:
                    violations.append(
                        self.violation(
                            row,
                            column,
                            value,
                            "El valor tiene espacios de más o caracteres invisibles",
                            f"Escriba '{clean_text(value)}'",
                        )
                    )
        return violations
