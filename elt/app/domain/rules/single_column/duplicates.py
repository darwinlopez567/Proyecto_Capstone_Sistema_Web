import pandas as pd

from app.domain.rules.base import ROW_NUMBER, MissingColumns, Rule
from app.domain.rules.registry import registry
from app.domain.values import clean_text


@registry.register
class DuplicatesRule(Rule):
    """No puede haber dos filas con la misma combinación de columnas clave."""

    code = "sin_duplicados"
    description = "Sin duplicados (combinación de columnas clave)"
    missing_columns = MissingColumns.SKIP_RULE

    def validar(self, data: pd.DataFrame) -> list:
        columns = self.config.columns
        seen: dict[tuple, int] = {}
        violations = []
        for record in data.to_dict("records"):
            key = tuple(clean_text(record[c]).casefold() for c in columns)
            if not any(key):
                continue
            row = record[ROW_NUMBER]
            if key in seen:
                shown = " / ".join(clean_text(record[c]) for c in columns)
                violations.append(
                    self.violation(
                        row,
                        ", ".join(columns),
                        shown,
                        f"Fila repetida: igual a la fila {seen[key]}",
                        "Elimine la fila repetida o corrija la clave",
                    )
                )
            else:
                seen[key] = row
        return violations
