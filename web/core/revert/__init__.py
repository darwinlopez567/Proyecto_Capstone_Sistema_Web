# Instantáneas de los elementos que se pueden revertir desde Trazabilidad. Cada
# servicio guarda en la bitácora cómo estaba el elemento antes y después del
# cambio; al revertir se vuelve al "antes" si nadie lo modificó después.

from .kinds import KINDS, Kind, RevertError


def get_kind(name: str) -> Kind | None:
    return KINDS.get(name)


def snapshot(kind: str, pk) -> dict | None:
    return KINDS[kind].capture(pk)


def payload(kind: str, pk, before: dict | None) -> dict:
    """Datos para revertir: before es None cuando el elemento se acaba de crear."""
    return {"tipo": kind, "id": pk, "antes": before, "despues": snapshot(kind, pk)}


__all__ = ["KINDS", "Kind", "RevertError", "get_kind", "payload", "snapshot"]
