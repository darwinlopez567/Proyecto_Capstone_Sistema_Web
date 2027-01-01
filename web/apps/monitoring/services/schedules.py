# Configuración del calendario de entregas (HU-26), con registro en la bitácora.

import json

from django.db import transaction

from apps.monitoring.repositories import Schedule, ScheduleRepository
from core.delivery_rules import DeliveryRule
from core.interfaces import AuditEntry, AuditLogger
from core.models import Category
from core.modules import Module
from core.repositories import CatalogRepository
from core.revert import payload, snapshot

KIND = "entregas"


class ScheduleService:
    def __init__(self, schedules: ScheduleRepository, catalogs: CatalogRepository, audit: AuditLogger):
        self.schedules = schedules
        self.catalogs = catalogs
        self.audit = audit

    def summary(self) -> list[dict]:
        """Regla general de cada categoría y cuántas plantas activas la siguen."""
        plants = dict(self.catalogs.active_plants().values_list("id", "name"))
        schedules = self.schedules.all()
        rows = []
        for category in self.schedules.categories():
            schedule = schedules[category.pk]
            exceptions = [plants[pk] for pk in schedule.exceptions if pk in plants]
            applies = sum(pk in plants for pk in schedule.plants)
            rows.append(
                {
                    "category": category,
                    "rule": schedule.general,
                    "following": applies - len(exceptions),
                    "exceptions": sorted(exceptions),
                    "not_applicable": len(plants) - applies,
                }
            )
        return rows

    @transaction.atomic
    def save(
        self, category: Category, general: DeliveryRule, plants: dict[int, DeliveryRule | None], user
    ) -> bool:
        """Guarda la regla general y la de las plantas activas. Devuelve False si no cambió nada."""
        old = self.schedules.get(category.pk)
        active = set(self.catalogs.active_plants().values_list("id", flat=True))
        kept = {pk: rule for pk, rule in old.plants.items() if pk not in active}
        new = Schedule(general, kept | plants)
        if new == old:
            return False
        before = snapshot(KIND, category.pk)
        self.schedules.save(category.pk, new)
        self._log(category, old, new, before, user)
        return True

    def _log(self, category, old: Schedule, new: Schedule, before: dict, user) -> None:
        names = self.catalogs.plant_names()
        old_text, new_text = old.describe(names), new.describe(names)
        changed = [key for key in new_text if new_text[key] != old_text[key]]
        entry = AuditEntry(
            user.pk,
            Module.MONITORING,
            "configurar_entregas",
            KIND,
            str(category.pk),
            json.dumps({key: old_text[key] for key in changed}, ensure_ascii=False),
            json.dumps(
                {"Categoría": category.name} | {key: new_text[key] for key in changed}, ensure_ascii=False
            ),
            revert=payload(KIND, category.pk, before),
        )
        self.audit.log(entry)
