# Qué análisis cuentan en «Cumplimiento de patógenos».

import json

from django.db import transaction

from apps.structures.models import Analysis
from core.interfaces import AuditEntry, AuditLogger
from core.models import Category
from core.modules import Module
from core.revert import get_kind, payload

KIND = "patogenos"
KIND_ID = "indicadores"


class PathogenService:
    def __init__(self, audit: AuditLogger):
        self.audit = audit

    def analyses(self):
        analyses = Analysis.objects.filter(category__kind=Category.Kind.COMPLIANCE, is_active=True)
        return analyses.select_related("category").order_by("category__name", "name")

    @transaction.atomic
    def save(self, marked: list[Analysis], user) -> bool:
        """Deja marcados solo los elegidos. Devuelve False si no cambió nada."""
        kind = get_kind(KIND)
        before = kind.capture(KIND_ID)
        # Los análisis desactivados no salen en la pantalla y conservan su marca.
        visible = {analysis.pk for analysis in self.analyses()}
        chosen = {analysis.pk for analysis in marked} | (set(before["analisis"]) - visible)
        after = {"analisis": sorted(chosen)}
        if after == before:
            return False
        kind.restore(KIND_ID, after)
        entry = AuditEntry(
            user.pk,
            Module.INDICATORS,
            "marcar_patogenos",
            KIND,
            KIND_ID,
            json.dumps(kind.describe(before), ensure_ascii=False),
            json.dumps(kind.describe(after), ensure_ascii=False),
            revert=payload(KIND, KIND_ID, before),
        )
        self.audit.log(entry)
        return True
