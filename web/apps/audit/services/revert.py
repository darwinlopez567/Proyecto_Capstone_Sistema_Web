# Revertir desde Trazabilidad un cambio de cualquier usuario (solo el administrador).
# No borra nada de la bitácora: deja un registro nuevo que dice qué se revirtió y por qué.

import json
from dataclasses import dataclass, field

from django.db import transaction
from django.utils.timezone import localtime

from apps.audit.catalog import action_label
from apps.audit.models import AuditLog
from core.interfaces import AuditEntry, AuditLogger
from core.revert import RevertError, get_kind, payload, snapshot


@dataclass
class RevertCheck:
    possible: bool
    reason: str = ""
    title: str = ""
    rows: list[dict] = field(default_factory=list)  # campo, ahora, quedará


def _payload(entry: AuditLog) -> dict | None:
    if not entry.revert_data:
        return None
    try:
        return json.loads(entry.revert_data)
    except ValueError:
        return None


class RevertService:
    def __init__(self, audit: AuditLogger):
        self.audit = audit

    def reverted_by(self, entry: AuditLog) -> AuditLog | None:
        return AuditLog.objects.filter(reverts_id=entry.pk).order_by("created_at").first()

    def check(self, entry: AuditLog) -> RevertCheck:
        data = _payload(entry)
        kind = get_kind(data["tipo"]) if data else None
        if kind is None:
            return RevertCheck(False, "Este cambio no se puede revertir.")
        title = kind.title(data["id"])
        later = self.reverted_by(entry)
        if later:
            return RevertCheck(
                False, f"Ya se revirtió el {localtime(later.created_at):%d/%m/%Y %H:%M}.", title
            )
        now = snapshot(data["tipo"], data["id"])
        if now is None:
            return RevertCheck(False, "El elemento ya no existe.", title)
        if now != data["despues"]:
            return RevertCheck(
                False,
                "El elemento cambió después de esta acción. Revierta primero los cambios más recientes.",
                title,
            )
        # Revertir una creación deja el elemento desactivado.
        target = data["antes"] if data["antes"] is not None else now | {"is_active": False}
        target_text = kind.describe(target)
        current_text = kind.describe(now)
        rows = [
            {"field": key, "now": current_text.get(key, "—"), "after": target_text.get(key, "—")}
            for key in dict.fromkeys([*current_text, *target_text])
        ]
        return RevertCheck(True, "", title, rows)

    @transaction.atomic
    def revert(self, entry: AuditLog, admin, reason: str) -> None:
        reason = (reason or "").strip()
        if not reason:
            raise RevertError("Escriba el motivo de la reversión.")
        check = self.check(entry)
        if not check.possible:
            raise RevertError(check.reason)
        data = _payload(entry)
        kind = get_kind(data["tipo"])
        before = snapshot(data["tipo"], data["id"])
        if data["antes"] is None:
            kind.undo_create(data["id"])
        else:
            kind.restore(data["id"], data["antes"])
        changes = {row["field"]: row for row in check.rows if row["now"] != row["after"]}
        old = {key: row["now"] for key, row in changes.items()}
        new = {key: row["after"] for key, row in changes.items()}
        new["Revierte"] = f"{action_label(entry.action)} del {localtime(entry.created_at):%d/%m/%Y %H:%M}"
        new["Motivo"] = reason
        self.audit.log(
            AuditEntry(
                admin.pk,
                entry.module,
                "revertir_cambio",
                entry.entity,
                entry.entity_id,
                json.dumps(old, ensure_ascii=False) if old else None,
                json.dumps(new, ensure_ascii=False),
                revert=payload(data["tipo"], data["id"], before),
                reverts_id=entry.pk,
            )
        )
