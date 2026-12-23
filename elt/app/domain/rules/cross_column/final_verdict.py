import pandas as pd

from app.domain.rules.base import CROSS_COLUMN, ROW_NUMBER, MissingColumns, Rule
from app.domain.rules.registry import registry
from app.domain.values import is_blank, normalize_compliance


@registry.register
class FinalVerdictRule(Rule):
    """El dictamen final debe ser NC si algún análisis es NC, y C si todos los evaluados son C."""

    code = "coherencia_dictamen"
    description = "Coherencia del dictamen final con los C/NC de la fila"
    missing_columns = MissingColumns.HANDLED
    stage = CROSS_COLUMN
    parameters = {"columna_dictamen": "columna del dictamen (por defecto la del rol DICTAMEN_FINAL)"}
    min_columns = 0

    def validar(self, data: pd.DataFrame) -> list:
        verdict_column = self.params.get("columna_dictamen") or self.context.roles.get("DICTAMEN_FINAL")
        chosen = set(self.config.columns)
        columns = [
            a.compliance_column
            for a in self.context.analyses
            if a.compliance_column in data and (not chosen or a.compliance_column in chosen)
        ]
        if not verdict_column or verdict_column not in data or not columns:
            return []
        violations = []
        for record in data.to_dict("records"):
            values = {normalize_compliance(record[c]) for c in columns}
            expected = "NC" if "NC" in values else "C" if "C" in values else None
            written = normalize_compliance(record[verdict_column])
            if expected and written == "NA" and is_blank(record[verdict_column]):
                violations.append(
                    self.violation(
                        int(record[ROW_NUMBER]),
                        verdict_column,
                        record[verdict_column],
                        f"El dictamen está vacío, pero según los análisis debería ser {expected}",
                        f"Escriba {expected} en el dictamen final",
                    )
                )
            elif expected and written in ("C", "NC") and written != expected:
                violations.append(
                    self.violation(
                        int(record[ROW_NUMBER]),
                        verdict_column,
                        record[verdict_column],
                        f"El dictamen dice {written}, pero según los análisis debería ser {expected}",
                        f"Escriba {expected} en el dictamen final",
                    )
                )
        return violations
