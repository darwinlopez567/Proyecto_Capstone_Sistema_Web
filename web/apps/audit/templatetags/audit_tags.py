# Filtros para mostrar los registros de la bitácora de forma legible.

import json

from django import template

from apps.audit.catalog import action_label, action_tone

register = template.Library()

register.filter("action_label", action_label)
register.filter("action_tone", action_tone)


def _as_dict(value):
    if not value:
        return {}
    try:
        data = json.loads(value)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


@register.simple_tag
def audit_changes(entry) -> list[dict]:
    """Lista campo, valor anterior y nuevo cuando los valores se guardaron como JSON."""
    old, new = _as_dict(entry.old_value), _as_dict(entry.new_value)
    if old is None or new is None:
        return []
    fields = list(dict.fromkeys([*old, *new]))
    return [{"field": f, "old": old.get(f), "new": new.get(f)} for f in fields if old.get(f) != new.get(f)]
