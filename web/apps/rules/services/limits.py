# Tabla de límites por análisis y producto (la usa la coherencia del C/NC).

import json

from apps.rules.models import Limit
from apps.rules.repositories import LimitRepository
from core.interfaces import AuditEntry, AuditLogger
from core.modules import Module


class LimitError(Exception):
    pass


def describe_limit(limit: Limit) -> dict:
    return {
        "Análisis": limit.analysis.name,
        "Producto": str(limit.product) if limit.product else "Todos",
        "Límite": limit.describe(),
        "Vigente desde": limit.valid_from.strftime("%d/%m/%Y"),
        "Vigente hasta": limit.valid_to.strftime("%d/%m/%Y") if limit.valid_to else "—",
    }


class LimitService:
    def __init__(self, repository: LimitRepository, audit: AuditLogger):
        self.repository = repository
        self.audit = audit

    def save(self, limit: Limit | None, admin, **fields) -> Limit:
        clash = self.repository.overlapping(
            fields["analysis"].pk,
            fields["product"].pk if fields.get("product") else None,
            fields["valid_from"],
            fields.get("valid_to"),
            exclude_id=limit.pk if limit else None,
        )
        if clash:
            raise LimitError(
                "Ya hay un límite para ese análisis y producto en esas fechas "
                f"({clash[0].describe()}). Cierre su vigencia antes de registrar otro."
            )
        old = describe_limit(limit) if limit else None
        limit = self.repository.save(limit, **fields)
        self._log(admin, "editar_limite" if old else "crear_limite", limit, old, describe_limit(limit))
        return limit

    def delete(self, limit: Limit, admin) -> None:
        old = describe_limit(limit)
        entry_id = limit.pk
        self.repository.delete(limit)
        limit.pk = entry_id
        self._log(admin, "eliminar_limite", limit, old, None)

    def _log(self, admin, action, limit, old, new) -> None:
        entry = AuditEntry(
            admin.pk,
            Module.RULES,
            action,
            "limite",
            str(limit.pk),
            json.dumps(old, ensure_ascii=False) if old else None,
            json.dumps(new, ensure_ascii=False) if new else None,
        )
        self.audit.log(entry)
