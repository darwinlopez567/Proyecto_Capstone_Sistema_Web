# Parámetros del cierre de periodos y de la conservación de archivos (HU-25).

import json

from django.db import transaction

from core.interfaces import AuditEntry, AuditLogger
from core.modules import Module
from core.parameters import get_int_parameter, save_parameters
from core.revert import payload, snapshot
from core.system_settings import SETTINGS, describe

KIND = "configuracion"
KIND_ID = "cierre"


class SettingsService:
    def __init__(self, audit: AuditLogger):
        self.audit = audit

    def current(self) -> dict[str, int]:
        return {key: get_int_parameter(key, setting.default) for key, setting in SETTINGS.items()}

    @transaction.atomic
    def save(self, values: dict[str, int], user) -> bool:
        """Guarda los parámetros. Devuelve False si no cambió nada."""
        before = snapshot(KIND, KIND_ID)
        changed = {key: value for key, value in values.items() if value != before[key]}
        if not changed:
            return False
        save_parameters(changed)
        old = describe({key: before[key] for key in changed})
        entry = AuditEntry(
            user.pk,
            Module.MONITORING,
            "configurar_cierre",
            KIND,
            KIND_ID,
            json.dumps(old, ensure_ascii=False),
            json.dumps(describe(changed), ensure_ascii=False),
            revert=payload(KIND, KIND_ID, before),
        )
        self.audit.log(entry)
        return True
