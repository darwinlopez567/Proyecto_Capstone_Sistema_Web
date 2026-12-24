# Motor de validación: ejecuta las reglas en el orden fijo del sistema.

from dataclasses import dataclass, field

import pandas as pd

from app.domain.models import CategoryConfig, DataType, RuleConfig, Severity, Violation
from app.domain.rules import RuleContext, RuleRegistry
from app.domain.rules.base import CROSS_COLUMN, ROW_NUMBER, SINGLE_COLUMN, Rule
from app.domain.structure import KEY_ROLES
from app.domain.values import clean_text, normalize_compliance


@dataclass
class ValidationReport:
    violations: list[Violation] = field(default_factory=list)

    def rows_with_errors(self) -> set[int]:
        return {v.row for v in self.violations if v.severity == Severity.ERROR and v.row is not None}

    def rows_with_warnings(self) -> set[int]:
        return {v.row for v in self.violations if v.severity == Severity.WARNING and v.row is not None}


def structure_rules(config: CategoryConfig) -> list[RuleConfig]:
    """Reglas implícitas que se derivan de la estructura configurada."""
    rules = []
    present = [c.name for c in config.columns]
    if present:
        rules.append(RuleConfig("sin_errores_formula", present, message=""))
    # "Obligatoria" solo exige que la columna venga en el Excel; vacía o con N/A es válida porque
    # hay plantas que no hacen ese análisis. La fecha de muestreo y la planta sí necesitan dato.
    required = [c.name for c in config.columns if c.role in KEY_ROLES]
    if required:
        rules.append(RuleConfig("obligatorio", required, message=""))
    compliance = [c.name for c in config.columns if c.data_type == DataType.COMPLIANCE]
    if compliance:
        rules.append(RuleConfig("valor_cumplimiento", compliance, message=""))
    return rules


def clean_compliance(data: pd.DataFrame, config: CategoryConfig) -> tuple[pd.DataFrame, list[Violation]]:
    """Quita los espacios de más en las celdas C/NC y deja una advertencia por cada una."""
    cleaned = data.copy()
    warnings = []
    for column in (c.name for c in config.columns if c.data_type == DataType.COMPLIANCE):
        if column not in data:
            continue
        for index, row, value in zip(data.index, data[ROW_NUMBER], data[column], strict=True):
            text = clean_text(value)
            if not isinstance(value, str) or value == text or normalize_compliance(value) is None:
                continue
            cleaned.at[index, column] = text
            warnings.append(
                Violation(
                    row=int(row),
                    column=column,
                    severity=Severity.WARNING,
                    reason=f"La celda tenía espacios de más ('{value}'); se tomó como {text}",
                    value=value,
                    correction=f"Escriba {text} sin espacios para que el dictamen del Excel se calcule bien",
                )
            )
    return cleaned, warnings


class ValidationEngine:
    def __init__(self, registry: RuleRegistry):
        self._registry = registry

    def validate(self, data: pd.DataFrame, config: CategoryConfig) -> ValidationReport:
        data, warnings = clean_compliance(data, config)
        report = ValidationReport(violations=warnings)
        context = RuleContext(analyses=config.analyses, roles=config.roles(), catalogs=config.catalogs)
        present = set(data.columns)

        def build(rules: list[RuleConfig]) -> list[Rule]:
            # Las reglas de columnas que el archivo no trae se saltan.
            adjusted = [self._registry.for_file(rule, present) for rule in rules]
            return [self._registry.build(rule, context) for rule in adjusted if rule is not None]

        configured = build(config.rules)
        stages = [
            build(structure_rules(config)),
            [rule for rule in configured if rule.stage == SINGLE_COLUMN],
            [rule for rule in configured if rule.stage == CROSS_COLUMN],
        ]
        for stage in stages:
            for rule in stage:
                report.violations.extend(rule.validar(data))
        return report
