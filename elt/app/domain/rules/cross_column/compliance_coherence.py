import pandas as pd

from app.domain.dates import parse_date
from app.domain.models import AnalysisSpec
from app.domain.rules.base import CROSS_COLUMN, ROW_NUMBER, Rule
from app.domain.rules.registry import registry
from app.domain.values import is_blank, normalize_compliance


@registry.register
class ComplianceCoherenceRule(Rule):
    """El C/NC que escribió el analista debe coincidir con el resultado frente a la tabla de límites."""

    code = "coherencia_cumplimiento"
    description = "Coherencia del C/NC con la tabla de límites"
    stage = CROSS_COLUMN
    parameters = {
        "columna_producto": "columna con el código del producto (por defecto la del rol PRODUCTO_CODIGO)",
        "columna_fecha": "columna con la fecha de muestreo (por defecto la del rol FECHA_MUESTREO)",
    }
    min_columns = 0

    def _analyses(self) -> list[AnalysisSpec]:
        # Sin columnas elegidas se revisan todos los análisis que tienen resultado y C/NC.
        chosen = set(self.config.columns)
        return [
            a
            for a in self.context.analyses
            if a.result_column
            and a.compliance_column
            and (not chosen or chosen & {a.result_column, a.compliance_column})
        ]

    def validar(self, data: pd.DataFrame) -> list:
        product_column = self.params.get("columna_producto") or self.context.roles.get("PRODUCTO_CODIGO")
        date_column = self.params.get("columna_fecha") or self.context.roles.get("FECHA_MUESTREO")
        violations = []
        for analysis in self._analyses():
            if analysis.result_column not in data or analysis.compliance_column not in data:
                continue
            for _, record in data.iterrows():
                product = record.get(product_column) if product_column else None
                day = parse_date(record.get(date_column)) if date_column else None
                violation = self._check(record, analysis, product, day)
                if violation:
                    violations.append(violation)
        return violations

    def _check(self, record: pd.Series, analysis: AnalysisSpec, product, day):
        result = record[analysis.result_column]
        written = normalize_compliance(record[analysis.compliance_column])
        if written not in ("C", "NC") or is_blank(result):
            return None
        limit = self.context.limits.find(analysis.analysis_id, product, day)
        expected = limit.expected(result) if limit else None
        if expected is None or expected == written:
            return None
        return self.violation(
            int(record[ROW_NUMBER]),
            analysis.compliance_column,
            record[analysis.compliance_column],
            f"{analysis.name}: el resultado {result} (límite {limit.describe()}) es {expected}, no {written}",
            f"Escriba {expected} o revise el resultado",
        )
