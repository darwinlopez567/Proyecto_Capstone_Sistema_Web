# Alta, edición y activación de los catálogos (HU-41), con registro en la
# bitácora. Desactivar algo que todavía se usa exige confirmación.

import json

from apps.structures.catalog_types import CatalogType
from apps.structures.repositories import CatalogAdminRepository
from core.interfaces import AuditEntry, AuditLogger
from core.models import Plant
from core.modules import Module
from core.revert import payload, snapshot

USAGE_LABELS = {
    "active_users": "usuarios activos",
    "loads": "cargas registradas",
    "plants": "plantas que la entregan",
}


class CatalogService:
    def __init__(self, repository: CatalogAdminRepository, audit: AuditLogger):
        self.repository = repository
        self.audit = audit

    def save(self, catalog: CatalogType, item, values: dict, admin):
        old = self._snapshot(item) if item else None
        before = snapshot(catalog.entity, item.pk) if item else None
        item = self.repository.save(catalog.model, item, values)
        action = "editar_catalogo" if old else "crear_catalogo"
        self._log(admin, action, catalog, item, old, self._snapshot(item), before)
        return item

    def usage_warnings(self, item) -> list[str]:
        """Lo que queda afectado si se desactiva el elemento; vacío si no se usa."""
        usage = self.repository.usage(item)
        return [f"{count} {USAGE_LABELS[key]}" for key, count in usage.items() if count]

    def set_active(self, catalog: CatalogType, item, active: bool, admin) -> None:
        if item.is_active == active:
            return
        before = snapshot(catalog.entity, item.pk)
        self.repository.set_active(item, active)
        action = "activar_catalogo" if active else "desactivar_catalogo"
        new = {"Nombre": item.name, "Activo": "Sí" if active else "No"}
        self._log(admin, action, catalog, item, None, new, before)

    def _snapshot(self, item) -> dict:
        data = {"Nombre": item.name}
        if hasattr(item, "kind"):
            data |= {
                "Tipo": item.get_kind_display(),
                "Frecuencia": item.get_frequency_display(),
                "Día límite": item.get_deadline_day_display() if item.deadline_day else "Sin día fijo",
            }
        if isinstance(item, Plant):
            data["Categorías"] = ", ".join(self.repository.plant_category_names(item)) or "Ninguna"
        return data

    def _log(self, admin, action, catalog, item, old, new, before) -> None:
        entry = AuditEntry(
            admin.pk,
            Module.STRUCTURES,
            action,
            catalog.entity,
            str(item.pk),
            json.dumps(old, ensure_ascii=False) if old else None,
            json.dumps(new, ensure_ascii=False) if new else None,
            revert=payload(catalog.entity, item.pk, before),
        )
        self.audit.log(entry)
