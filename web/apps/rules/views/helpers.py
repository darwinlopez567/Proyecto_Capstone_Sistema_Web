from django.contrib import messages

from apps.rules.repositories import RuleRepository
from apps.rules.rule_types import describe_condition, get_type
from core.decorators import module_permission_required
from core.module_permissions import Action
from core.modules import Module

can_view = module_permission_required(Module.RULES)
can_configure = module_permission_required(Module.RULES, Action.CONFIGURE)


def user_can_configure(request) -> bool:
    return request.user.has_module_permission(Module.RULES, Action.CONFIGURE)


def rule_rows(rules, broken=frozenset()) -> list:
    """Agrega a cada regla el texto que se muestra en la tabla."""
    rows = list(rules)
    for rule in rows:
        rule_type = get_type(rule.rule_type)
        rule.type_label = rule_type.label if rule_type else rule.rule_type
        rule.is_cross = bool(rule_type and rule_type.is_cross)
        rule.condition = describe_condition(rule.rule_type, rule.columns, rule.params)
        rule.is_broken = rule.pk in broken
    return rows


def draft_or_message(request, category):
    draft = RuleRepository().draft(category.pk)
    if draft is None:
        messages.info(request, "No hay un borrador de reglas abierto para esta categoría.")
    return draft
