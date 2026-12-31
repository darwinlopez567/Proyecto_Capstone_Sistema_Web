# Edición de estructuras por categoría (HU-08): los cambios se hacen en un
# borrador y solo al publicarlo pasan a ser la versión que usan las cargas.

import json

from django.db import transaction
from django.utils import timezone

from apps.structures.models import Analysis, DataType, StructureColumn, StructureVersion
from apps.structures.repositories import StructureRepository
from core.interfaces import AuditEntry, AuditLogger
from core.models import Category
from core.modules import Module
from core.revert import payload, snapshot

from .header_import import compare_with_columns, merge_columns
from .powerbi_names import default_column_name
from .powerbi_views import PowerBIViews
from .sql_fields import connect_columns, july_table, matching_field
from .structure_checks import StructureReview, review_structure


class StructureError(Exception):
    pass


def describe_column(column: StructureColumn) -> dict:
    return {
        "Columna": column.name,
        "Orden": column.order,
        "Tipo": column.get_data_type_display(),
        "Obligatoria": "Sí" if column.required else "No",
        "Rol": column.get_role_display() if column.role else "—",
    }


def compare_versions(old_columns: list, new_columns: list) -> dict[str, list[str]]:
    """Columnas agregadas, quitadas y modificadas entre dos versiones."""
    old = {c.name.casefold(): c for c in old_columns}
    new = {c.name.casefold(): c for c in new_columns}
    fields = ("order", "data_type", "required", "role")
    changed = [
        new[key].name
        for key in new.keys() & old.keys()
        if any(getattr(new[key], f) != getattr(old[key], f) for f in fields)
    ]
    return {
        "added": [new[key].name for key in new.keys() - old.keys()],
        "removed": [old[key].name for key in old.keys() - new.keys()],
        "changed": sorted(changed),
    }


class StructureService:
    def __init__(self, repository: StructureRepository, audit: AuditLogger, views: PowerBIViews):
        self.repository = repository
        self.audit = audit
        self.views = views

    def open_draft(self, category: Category, admin) -> StructureVersion:
        draft = self.repository.draft(category.pk)
        if draft is not None:
            return draft
        if not category.is_active:
            raise StructureError(
                "La categoría está inactiva: actívela en Catálogos antes de editar su estructura."
            )
        base = self.repository.latest_published(category.pk)
        draft = self.repository.create_draft(category, base, admin.pk)
        origin = f"copia de la versión {base.number}" if base else "estructura nueva"
        self._log(admin, "crear_borrador_estructura", draft, new={"Versión": draft.number, "Origen": origin})
        return draft

    def draft_from(self, version: StructureVersion, admin) -> StructureVersion:
        """Abre un borrador que copia una versión anterior, para volver a ella con cambios."""
        if self.repository.draft(version.category_id) is not None:
            raise StructureError(
                "Ya hay un borrador abierto: publíquelo o descártelo antes de copiar otra versión."
            )
        if version.is_draft:
            raise StructureError("Solo se puede copiar una versión publicada.")
        if not version.category.is_active:
            raise StructureError(
                "La categoría está inactiva: actívela en Catálogos antes de editar su estructura."
            )
        draft = self.repository.create_draft(version.category, version, admin.pk)
        origin = f"copia de la versión {version.number}"
        self._log(admin, "crear_borrador_estructura", draft, new={"Versión": draft.number, "Origen": origin})
        return draft

    def activate(self, version: StructureVersion, admin) -> StructureVersion | None:
        """Vuelve vigente una versión publicada; la que estaba vigente pasa a anterior."""
        if version.is_draft:
            raise StructureError("Un borrador se publica, no se activa.")
        if version.is_current:
            raise StructureError(f"La versión {version.number} ya es la vigente.")
        review = self.review(version)
        if not review.can_publish:
            raise StructureError(
                f"La versión {version.number} no cumple las reglas actuales: {' '.join(review.problems)}"
            )
        before = snapshot("estructura", version.category_id)
        previous = self.repository.activate(version)
        self.views.refresh(version.category)
        new = {"Versión": version.number, "Reemplaza a": previous.number if previous else "—"}
        self._log(
            admin, "activar_estructura", version, new=new, revert=self._revert(version.category_id, before)
        )
        return previous

    def deactivate(self, category: Category, admin) -> StructureVersion:
        """Deja la categoría sin versión vigente: no se aceptan cargas hasta activar una."""
        before = snapshot("estructura", category.pk)
        current = self.repository.deactivate(category.pk)
        if current is None:
            raise StructureError(f"{category.name} no tiene una estructura vigente.")
        revert = self._revert(category.pk, before)
        self._log(admin, "desactivar_estructura", current, old={"Versión": current.number}, revert=revert)
        return current

    def _editable(self, version: StructureVersion) -> None:
        if not version.is_draft:
            raise StructureError("Solo se puede modificar un borrador; las versiones publicadas no cambian.")

    def save_settings(self, draft: StructureVersion, admin, **fields) -> None:
        self._editable(draft)
        self.repository.save_settings(draft, **fields)

    def _check_column(self, draft, name: str, role: str | None, exclude_id=None) -> None:
        if self.repository.name_taken(draft, name, exclude_id):
            raise StructureError(f"Ya existe la columna «{name}» en esta versión.")
        if role and (other := self.repository.role_taken(draft, role, exclude_id)):
            raise StructureError(f"El rol ya está asignado a la columna «{other.name}».")

    def add_column(self, draft: StructureVersion, admin, **fields) -> StructureColumn:
        self._editable(draft)
        if not self.repository.columns(draft).exists():
            raise StructureError(
                "La estructura se crea desde el Excel de la categoría; "
                "a mano solo se agregan columnas nuevas."
            )
        self._check_column(draft, fields["name"], fields.get("role"))
        table = july_table(draft.category)
        sql_field = matching_field(fields["name"], table[1]) if table else None
        fields.setdefault("powerbi_name", sql_field or default_column_name(fields["name"]))
        column = self.repository.add_column(draft, **fields)
        self._log(admin, "editar_estructura", draft, new={"Agregó": describe_column(column)})
        return column

    def update_column(self, column: StructureColumn, admin, **fields) -> None:
        self._editable(column.version)
        self._check_column(column.version, fields["name"], fields.get("role"), exclude_id=column.pk)
        old = describe_column(column)
        self.repository.update_column(column, **fields)
        self._log(
            admin,
            "editar_estructura",
            column.version,
            old={"Columna": old},
            new={"Columna": describe_column(column)},
        )

    def set_data_type(self, draft: StructureVersion, admin, column_ids: list[int], data_type: str) -> int:
        """Pone el mismo tipo de dato a varias columnas del borrador."""
        self._editable(draft)
        names = self.repository.set_data_type(draft, column_ids, data_type)
        if names:
            new = {"Tipo": DataType(data_type).label, "Columnas": ", ".join(names)}
            self._log(admin, "editar_estructura", draft, new=new)
        return len(names)

    def delete_column(self, column: StructureColumn, admin) -> None:
        self._editable(column.version)
        old = describe_column(column)
        self.repository.delete_column(column)
        self._log(admin, "editar_estructura", column.version, old={"Quitó": old})

    def move_column(self, column: StructureColumn, offset: int) -> None:
        self._editable(column.version)
        self.repository.move_column(column, offset)

    def import_columns(
        self,
        draft: StructureVersion,
        admin,
        detected: list[dict],
        settings: dict,
        analyses: list[dict] = (),
        completions: list[dict] = (),
    ) -> dict:
        """Deja el borrador con las columnas leídas del Excel, en el orden del archivo."""
        self._editable(draft)
        existing = list(self.repository.columns(draft))
        changes = compare_with_columns(existing, detected)
        with transaction.atomic():
            names = [item["name"] for item in detected]
            saved = {c.name: c.powerbi_name for c in existing}
            connection = connect_columns(draft.category, names, saved)
            sql_fields = connection.fields if connection else {}
            self.repository.replace_columns(draft, merge_columns(existing, detected, sql_fields))
            self.repository.save_settings(draft, **settings)
            created = [
                self.repository.save_analysis(None, draft.category, **fields).name
                for fields in analyses
                if not self.repository.analysis_name_taken(draft.category, fields["name"])
            ]
            # Análisis creados antes sin columna de resultado: se completan con la que se encontró ahora.
            saved = {a.pk: a for a in self.repository.analyses(draft.category_id, only_active=False)}
            completed = [
                self.repository.save_analysis(
                    saved[item["id"]], draft.category, result_column=item["result_column"]
                )
                for item in completions
                if item["id"] in saved and not saved[item["id"]].result_column
            ]
        summary = {
            "Hoja": settings.get("sheet_name") or "primera hoja",
            "Fila de encabezados": settings.get("header_row"),
            "Columnas": len(detected),
            "Nuevas": ", ".join(changes["new"]) or "—",
            "Quitadas": ", ".join(changes["removed"]) or "—",
            "Análisis creados": ", ".join(created) or "—",
        }
        if completed:
            summary["Resultado completado en"] = ", ".join(a.name for a in completed)
        self._log(admin, "importar_estructura", draft, new=summary)
        return {"analyses": created, **changes}

    def review(self, version: StructureVersion) -> StructureReview:
        columns = list(self.repository.columns(version))
        analyses = list(self.repository.analyses(version.category_id))
        return review_structure(version.category, columns, analyses)

    def publish(self, draft: StructureVersion, admin, notes: str = "") -> StructureVersion:
        self._editable(draft)
        review = self.review(draft)
        if not review.can_publish:
            raise StructureError("Corrija los problemas de la estructura antes de publicarla.")
        if notes:
            self.repository.save_settings(draft, notes=notes)
        before = snapshot("estructura", draft.category_id)
        previous = self.repository.publish(draft, admin.pk, timezone.now())
        self.views.refresh(draft.category)
        new_columns = list(self.repository.columns(draft))
        changes = compare_versions(list(self.repository.columns(previous)) if previous else [], new_columns)
        summary = {
            "Versión": draft.number,
            "Reemplaza a": previous.number if previous else "—",
            "Columnas": len(new_columns),
            "Agregadas": ", ".join(changes["added"]) or "—",
            "Quitadas": ", ".join(changes["removed"]) or "—",
            "Modificadas": ", ".join(changes["changed"]) or "—",
        }
        self._log(
            admin, "publicar_estructura", draft, new=summary, revert=self._revert(draft.category_id, before)
        )
        return draft

    def discard(self, draft: StructureVersion, admin) -> None:
        self._editable(draft)
        entry_id, number = draft.pk, draft.number
        self.repository.delete_draft(draft)
        draft.pk = entry_id
        self._log(admin, "descartar_borrador_estructura", draft, old={"Versión": number})

    def save_analysis(self, analysis: Analysis | None, category: Category, admin, **fields) -> Analysis:
        if self.repository.analysis_name_taken(category, fields["name"], analysis.pk if analysis else None):
            raise StructureError(f"Ya existe el análisis «{fields['name']}» en esta categoría.")
        old = self._describe_analysis(analysis) if analysis else None
        analysis = self.repository.save_analysis(analysis, category, **fields)
        action = "editar_analisis" if old else "crear_analisis"
        self._log(admin, action, analysis, old=old, new=self._describe_analysis(analysis), entity="analisis")
        return analysis

    def set_analysis_active(self, analysis: Analysis, admin, active: bool) -> None:
        self.repository.save_analysis(analysis, analysis.category, is_active=active)
        action = "activar_analisis" if active else "desactivar_analisis"
        self._log(admin, action, analysis, new={"Análisis": analysis.name}, entity="analisis")

    @staticmethod
    def _describe_analysis(analysis: Analysis) -> dict:
        return {
            "Análisis": analysis.name,
            "Unidad": analysis.unit or "—",
            "Resultado": analysis.result_column or "—",
            "Cumplimiento": analysis.compliance_column or "—",
        }

    @staticmethod
    def _revert(category_id: int, before: dict) -> dict:
        return payload("estructura", category_id, before)

    def _log(self, admin, action, item, old=None, new=None, entity="estructura", revert=None) -> None:
        entry = AuditEntry(
            admin.pk,
            Module.STRUCTURES,
            action,
            entity,
            str(item.pk),
            json.dumps(old, ensure_ascii=False) if old else None,
            json.dumps(new, ensure_ascii=False) if new else None,
            revert=revert,
        )
        self.audit.log(entry)
