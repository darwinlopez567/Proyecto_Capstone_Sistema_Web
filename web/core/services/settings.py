# Guarda los parámetros de una pantalla de configuración (HU-25 y HU-31).

import json

from django.db import transaction

from core.interfaces import AuditEntry, AuditLogger
from core.parameters import save_parameters
from core.revert import payload
from core.system_settings import SettingGroup

KIND = "configuracion"


class SettingsService:
    def __init__(self, group: SettingGroup, audit: AuditLogger):
        self.group = group
        self.audit = audit

    def current(self) -> dict[str, int]:
        return self.group.current()

    @transaction.atomic
    def save(self, values: dict[str, int], user) -> bool:
        """Guarda los parámetros. Devuelve False si no cambió nada."""
        before = self.current()
        changed = {key: value for key, value in values.items() if value != before[key]}
        if not changed:
            return False
        save_parameters(changed)
        old = self.group.describe({key: before[key] for key in changed})
        entry = AuditEntry(
            user.pk,
            self.group.module,
            self.group.action,
            KIND,
            self.group.key,
            json.dumps(old, ensure_ascii=False),
            json.dumps(self.group.describe(changed), ensure_ascii=False),
            revert=payload(KIND, self.group.key, before),
        )
        self.audit.log(entry)
        return True
