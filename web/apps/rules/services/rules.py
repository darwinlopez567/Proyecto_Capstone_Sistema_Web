# Configuración de reglas por categoría: los cambios se hacen en un borrador y
# solo al publicarlo los usa el servicio ELT en las cargas.

import json

from django.utils import timezone

from apps.rules.models import Rule, RuleVersion
from apps.rules.repositories import RuleRepository
from apps.rules.rule_types import describe_condition, get_type, validate_rule
from apps.structures.repositories import StructureRepository
from core.interfaces import AuditEntry, AuditLogger
from core.models import Category
from core.modules import Module
from core.revert import payload, snapshot

from .catalog_lists import catalog_columns
from .review import RuleReview, review_rules


class RuleError(Exception):
    pass


def describe_rule(rule: Rule) -> dict:
    rule_type = get_type(rule.rule_type)
    return {
        "Tipo": rule_type.label if rule_type else rule.rule_type,
        "Columnas": ", ".join(rule.columns) or "Todas las que apliquen",
        "Condición": describe_condition(rule.rule_type, rule.columns, rule.params),
        "Severidad": rule.get_severity_display(),
        "Mensaje": rule.message or "—",
        "Activa": "Sí" if rule.is_active else "No",
    }


class RuleService:
    def __init__(
        self,
        repository: RuleRepository,
        structures: StructureRepository,
        audit: AuditLogger,
    ):
        self.repository = repository
        self.structures = structures
        self.audit = audit

    def columns(self, category_id: int) -> list[str]:
        return [c.name for c in self.structures.current_columns(category_id).order_by("order")]

    def catalogs(self, category_id: int) -> dict[str, dict]:
        return catalog_columns(self.structures.current_columns(category_id))

    def open_draft(self, category: Category, admin) -> RuleVersion:
        draft = self.repository.draft(category.pk)
        if draft is not None:
            return draft
        if not category.is_active:
            raise RuleError("La categoría está inactiva: actívela en Catálogos antes de editar sus reglas.")
        if self.structures.current_version(category.pk) is None:
            raise RuleError("Publique primero la estructura de la categoría: las reglas usan sus columnas.")
        base = self.repository.latest_published(category.pk)
        draft = self.repository.create_draft(category, base, admin.pk)
        origin = f"copia de la versión {base.number}" if base else "reglas nuevas"
        self._log(admin, "crear_borrador_reglas", draft, new={"Versión": draft.number, "Origen": origin})
        return draft

    def draft_from(self, version: RuleVersion, admin) -> RuleVersion:
        if self.repository.draft(version.category_id) is not None:
            raise RuleError(
                "Ya hay un borrador abierto: publíquelo o descártelo antes de copiar otra versión."
            )
        if version.is_draft:
            raise RuleError("Solo se puede copiar una versión publicada.")
        draft = self.repository.create_draft(version.category, version, admin.pk)
        new = {"Versión": draft.number, "Origen": f"copia de la versión {version.number}"}
        self._log(admin, "crear_borrador_reglas", draft, new=new)
        return draft

    def _editable(self, version: RuleVersion) -> None:
        if not version.is_draft:
            raise RuleError("Solo se puede modificar un borrador; las versiones publicadas no cambian.")

    def save_rule(self, rule: Rule | None, draft: RuleVersion, admin, **fields) -> Rule:
        self._editable(draft)
        errors = validate_rule(
            fields["rule_type"],
            fields["columns"],
            fields["params"],
            self.columns(draft.category_id),
            self.catalogs(draft.category_id),
        )
        if errors:
            raise RuleError(" ".join(errors))
        old = describe_rule(rule) if rule else None
        rule = self.repository.save_rule(rule, draft, **fields)
        action = "editar_regla" if old else "crear_regla"
        self._log(admin, action, draft, old=old, new=describe_rule(rule))
        return rule

    def set_active(self, rule: Rule, admin, active: bool) -> None:
        self._editable(rule.version)
        self.repository.save_rule(rule, rule.version, is_active=active)
        action = "activar_regla" if active else "desactivar_regla"
        self._log(admin, action, rule.version, new=describe_rule(rule))

    def delete_rule(self, rule: Rule, admin) -> None:
        self._editable(rule.version)
        old = describe_rule(rule)
        self.repository.delete_rule(rule)
        self._log(admin, "eliminar_regla", rule.version, old=old)

    def review(self, version: RuleVersion) -> RuleReview:
        rules = list(self.repository.rules(version))
        return review_rules(rules, self.columns(version.category_id), self.catalogs(version.category_id))

    def publish(self, draft: RuleVersion, admin, notes: str = "") -> RuleVersion:
        self._editable(draft)
        if not self.review(draft).can_publish:
            raise RuleError("Corrija los problemas de las reglas antes de publicarlas.")
        if notes:
            self.repository.save_notes(draft, notes)
        before = snapshot("reglas", draft.category_id)
        previous = self.repository.publish(draft, admin.pk, timezone.now())
        rules = [r for r in self.repository.rules(draft) if r.is_active]
        summary = {
            "Versión": draft.number,
            "Reemplaza a": previous.number if previous else "—",
            "Reglas activas": len(rules),
            "De error": sum(1 for r in rules if r.severity == "ERROR"),
            "De advertencia": sum(1 for r in rules if r.severity != "ERROR"),
        }
        revert = payload("reglas", draft.category_id, before)
        self._log(admin, "publicar_reglas", draft, new=summary, revert=revert)
        return draft

    def activate(self, version: RuleVersion, admin) -> RuleVersion | None:
        if version.is_draft:
            raise RuleError("Un borrador se publica, no se activa.")
        if version.is_current:
            raise RuleError(f"La versión {version.number} ya es la vigente.")
        review = self.review(version)
        if not review.can_publish:
            raise RuleError(
                f"La versión {version.number} no sirve con la estructura actual: {review.problems[0]}"
            )
        before = snapshot("reglas", version.category_id)
        previous = self.repository.activate(version)
        new = {"Versión": version.number, "Reemplaza a": previous.number if previous else "—"}
        revert = payload("reglas", version.category_id, before)
        self._log(admin, "activar_reglas", version, new=new, revert=revert)
        return previous

    def discard(self, draft: RuleVersion, admin) -> None:
        self._editable(draft)
        entry_id, number = draft.pk, draft.number
        self.repository.delete_draft(draft)
        draft.pk = entry_id
        self._log(admin, "descartar_borrador_reglas", draft, old={"Versión": number})

    def _log(self, admin, action, version, old=None, new=None, revert=None) -> None:
        entry = AuditEntry(
            admin.pk,
            Module.RULES,
            action,
            "regla_version",
            str(version.pk),
            json.dumps(old, ensure_ascii=False) if old else None,
            json.dumps(new, ensure_ascii=False) if new else None,
            revert=revert,
        )
        self.audit.log(entry)
