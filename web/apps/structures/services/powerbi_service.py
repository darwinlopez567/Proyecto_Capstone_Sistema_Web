# Tabla SQL de la categoría (vista en dbo) y campo de cada columna. Las columnas
# se editan en el borrador; la tabla es de la categoría y se aplica en seguida si
# ya hay una versión vigente.

import json

from django.db import transaction

from apps.structures.models import StructureVersion
from apps.structures.repositories import StructureRepository
from core.interfaces import AuditEntry, AuditLogger
from core.models import Category
from core.modules import Module

from .powerbi_names import RESERVED_VIEWS, default_column_name, name_problem
from .powerbi_views import PowerBIViews, view_name


class PowerBIError(Exception):
    pass


class PowerBIService:
    def __init__(self, repository: StructureRepository, audit: AuditLogger, views: PowerBIViews):
        self.repository = repository
        self.audit = audit
        self.views = views

    def check_view(self, category: Category, name: str) -> None:
        if problem := name_problem(name):
            raise PowerBIError(f"Nombre de la tabla SQL: {problem}")
        if name.casefold() in RESERVED_VIEWS:
            raise PowerBIError(f"«{name}» es una tabla fija del modelo de julio; use otro nombre.")
        other = Category.objects.exclude(pk=category.pk).filter(powerbi_view__iexact=name).first()
        if other is not None:
            raise PowerBIError(f"La categoría {other.name} ya usa la tabla SQL «{name}».")
        if self.views.table_exists(name):
            raise PowerBIError(f"Ya existe una tabla «{name}» en la base de datos; use otro nombre.")

    def check_columns(self, names: dict[int, str], labels: dict[int, str]) -> None:
        seen: dict[str, int] = {}
        for column_id, name in names.items():
            if problem := name_problem(name):
                raise PowerBIError(f"Columna «{labels[column_id]}»: {problem}")
            if name.casefold() in seen:
                raise PowerBIError(f"El campo «{name}» está elegido en dos columnas.")
            seen[name.casefold()] = column_id

    @transaction.atomic
    def save(self, draft: StructureVersion, admin, view: str, names: dict[int, str]) -> None:
        category = draft.category
        columns = {c.pk: c for c in self.repository.columns(draft)}
        self.check_view(category, view)
        self.check_columns(names, {pk: c.name for pk, c in columns.items()})
        old_view = view_name(category)
        before = {c.name: c.powerbi_name or default_column_name(c.name) for c in columns.values()}
        for column_id, name in names.items():
            column = columns[column_id]
            if column.powerbi_name != name:
                column.powerbi_name = name
                column.save(update_fields=["powerbi_name"])
        if category.powerbi_view != view:
            category.powerbi_view = view
            category.save(update_fields=["powerbi_view"])
            if old_view.casefold() != view.casefold():
                self.views.drop(old_view)
            self.views.refresh(category)
        after = {c.name: c.powerbi_name for c in columns.values()}
        changed = {k: v for k, v in after.items() if before.get(k) != v}
        details = {"Tabla SQL": f"{old_view} → {view}" if old_view != view else view, **changed}
        self.audit.log(
            AuditEntry(
                admin.pk,
                Module.STRUCTURES,
                "nombres_powerbi",
                "estructura",
                str(draft.pk),
                None,
                json.dumps(details, ensure_ascii=False),
            )
        )
