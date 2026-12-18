# Revisión de una versión de reglas frente a la estructura vigente de la categoría.

from dataclasses import dataclass, field

from apps.rules.rule_types import get_type, validate_rule


@dataclass
class RuleReview:
    problems: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    broken: set[int] = field(default_factory=set)

    @property
    def can_publish(self) -> bool:
        return not self.problems


def _used_columns(rule) -> list[str]:
    keys = ("columna_producto", "columna_fecha", "columna_dictamen")
    extra = [rule.params.get(k) for k in keys if rule.params.get(k)]
    return list(rule.columns) + extra


def review_rules(rules: list, columns: list[str], analyses: list, limit_count: int) -> RuleReview:
    review = RuleReview()
    if not columns:
        review.problems.append(
            "La categoría no tiene una estructura vigente: publique primero la estructura."
        )
        return review
    active = [r for r in rules if r.is_active]
    if not active:
        review.warnings.append("No hay reglas activas: las cargas solo se revisarán contra la estructura.")
    for rule in active:
        rule_type = get_type(rule.rule_type)
        label = rule_type.label if rule_type else rule.rule_type
        missing = [c for c in _used_columns(rule) if c not in columns]
        errors = (
            validate_rule(rule.rule_type, list(rule.columns), rule.params, columns) if not missing else []
        )
        if missing:
            review.problems.append(f"«{label}» usa columnas que ya no existen: {', '.join(missing)}.")
        elif errors:
            review.problems.append(f"«{label}»: {' '.join(errors)}")
        if missing or errors:
            review.broken.add(rule.pk)
    if any(r.rule_type == "coherencia_cumplimiento" for r in active):
        if not any(a.result_column and a.compliance_column for a in analyses):
            review.warnings.append(
                "La coherencia C/NC necesita análisis con columna de resultado y de cumplimiento."
            )
        if not limit_count:
            review.warnings.append("La coherencia C/NC no hará nada hasta registrar la tabla de límites.")
    return review
