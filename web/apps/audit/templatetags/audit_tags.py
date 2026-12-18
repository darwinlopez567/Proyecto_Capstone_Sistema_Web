# Filtros para mostrar los registros de la bitácora de forma legible.

from django import template

from apps.audit.catalog import action_label, action_tone
from apps.audit.services.changes import entry_changes

register = template.Library()

register.filter("action_label", action_label)
register.filter("action_tone", action_tone)


@register.simple_tag
def audit_changes(entry) -> list[dict]:
    return entry_changes(entry)
