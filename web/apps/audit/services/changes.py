# Lectura legible de un registro de la bitácora: qué campos cambiaron y un
# texto corto del detalle. Lo usan la pantalla y el informe PDF.

import json


def _as_dict(value):
    if not value:
        return {}
    try:
        data = json.loads(value)
    except ValueError:
        return None
    return data if isinstance(data, dict) else None


def entry_changes(entry) -> list[dict]:
    """Campo, valor anterior y nuevo cuando los valores se guardaron como JSON."""
    old, new = _as_dict(entry.old_value), _as_dict(entry.new_value)
    if old is None or new is None:
        return []
    fields = list(dict.fromkeys([*old, *new]))
    return [{"field": f, "old": old.get(f), "new": new.get(f)} for f in fields if old.get(f) != new.get(f)]


def _text(value) -> str:
    if isinstance(value, dict):
        return ", ".join(f"{k}: {_text(v)}" for k, v in value.items())
    return "—" if value in (None, "") else str(value)


def entry_detail(entry) -> str:
    """Detalle en una línea por cambio, para el informe."""
    changes = entry_changes(entry)
    if changes:
        lines = []
        for change in changes:
            before = f"{_text(change['old'])} → " if change["old"] is not None else ""
            lines.append(f"{change['field']}: {before}{_text(change['new'])}")
        return "\n".join(lines)
    detail = entry.entity.capitalize() + (f" #{entry.entity_id}" if entry.entity_id else "")
    if entry.new_value:
        detail += f" · {entry.new_value}"
    return detail
