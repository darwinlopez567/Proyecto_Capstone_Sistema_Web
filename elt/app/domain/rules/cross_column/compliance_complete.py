import pandas as pd

from app.domain.models import AnalysisSpec
from app.domain.rules.base import CROSS_COLUMN, ROW_NUMBER, MissingColumns, Rule
from app.domain.rules.registry import registry
from app.domain.values import is_blank, normalize_compliance


@registry.register
class ComplianceCompleteRule(Rule):
    """Con resultado, el C/NC debe ser C o NC; sin resultado, debe ser N/A o quedar vacío."""

    code = "cumplimiento_completo"
    description = "Resultado y C/NC completos"
    missing_columns = MissingColumns.HANDLED
    stage = CROSS_COLUMN
    min_columns = 0

    def _analyses(self) -> list[AnalysisSpec]:
        # Sin columnas elegidas se revisan todos los análisis con resultado y C/NC.
        chosen = set(self.config.columns)
        return [
            a
            for a in self.context.analyses
            if a.result_column
            and a.compliance_column
            and (not chosen or chosen & {a.result_column, a.compliance_column})
        ]

    def validar(self, data: pd.DataFrame) -> list:
        violations = []
        for analysis in self._analyses():
            if analysis.result_column not in data or analysis.compliance_column not in data:
                continue
            rows = zip(
                data[ROW_NUMBER], data[analysis.result_column], data[analysis.compliance_column], strict=True
            )
            for row, result, compliance in rows:
                violation = self._check(int(row), analysis, result, compliance)
                if violation:
                    violations.append(violation)
        return violations

    def _check(self, row: int, analysis: AnalysisSpec, result, compliance):
        value = normalize_compliance(compliance)
        column = analysis.compliance_column
        if not is_blank(result) and value not in ("C", "NC"):
            return self.violation(
                row,
                column,
                compliance,
                f"{analysis.name} tiene resultado ({result}), pero su C/NC no es C ni NC",
                "Escriba C o NC",
            )
        if is_blank(result) and value in ("C", "NC"):
            return self.violation(
                row,
                column,
                compliance,
                f"{analysis.name} no tiene resultado, pero su C/NC dice {value}",
                "Escriba N/A o deje la celda vacía, o complete el resultado",
            )
        return None
