# Consultas y cambios de las estructuras por categoría (HU-08). Otros módulos
# (reglas, cargas) usan current_version, current_columns y analyses.

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import Count, Max, Q

from apps.structures.models import Analysis, StructureColumn, StructureVersion
from apps.structures.pathogens import is_common_pathogen
from apps.uploads.models import Load
from core.models import Category, Plant


def user_names(ids: set[int]) -> dict[int, str]:
    users = get_user_model().objects.filter(pk__in=ids)
    return {user.pk: user.full_name for user in users}


class StructureRepository:
    def categories_overview(self):
        return Category.objects.annotate(
            current_number=Max("structure_versions__number", filter=Q(structure_versions__is_current=True)),
            draft_count=Count("structure_versions", filter=Q(structure_versions__published_at__isnull=True)),
            analysis_count=Count("analyses", filter=Q(analyses__is_active=True), distinct=True),
        ).order_by("-is_active", "name")

    def current_version(self, category_id: int) -> StructureVersion | None:
        return StructureVersion.objects.filter(category_id=category_id, is_current=True).first()

    def current_columns(self, category_id: int):
        return StructureColumn.objects.filter(version__category_id=category_id, version__is_current=True)

    def draft(self, category_id: int) -> StructureVersion | None:
        return StructureVersion.objects.filter(category_id=category_id, published_at__isnull=True).first()

    def latest_published(self, category_id: int) -> StructureVersion | None:
        versions = StructureVersion.objects.filter(category_id=category_id, published_at__isnull=False)
        return versions.order_by("-is_current", "-number").first()

    def versions(self, category_id: int):
        return StructureVersion.objects.filter(category_id=category_id).annotate(
            column_count=Count("columns")
        )

    def version(self, category_id: int, number: int) -> StructureVersion | None:
        return StructureVersion.objects.filter(category_id=category_id, number=number).first()

    def previous_published(self, version: StructureVersion) -> StructureVersion | None:
        versions = StructureVersion.objects.filter(
            category_id=version.category_id, number__lt=version.number, published_at__isnull=False
        )
        return versions.order_by("-number").first()

    def history(self, category_id: int) -> list[StructureVersion]:
        """Versiones con su número de columnas, cargas y el nombre de quien las publicó."""
        versions = list(self.versions(category_id))
        loads = dict(
            Load.objects.filter(structure_version_id__in=[v.pk for v in versions])
            .values("structure_version_id")
            .annotate(total=Count("id"))
            .values_list("structure_version_id", "total")
        )
        names = user_names({v.published_by or v.created_by for v in versions} - {None})
        for version in versions:
            version.load_count = loads.get(version.pk, 0)
            version.author = names.get(version.published_by or version.created_by, "")
        return versions

    def loads(self, version: StructureVersion, limit: int = 10) -> tuple[list[Load], int]:
        loads = Load.objects.filter(structure_version_id=version.pk)
        recent = list(loads[:limit])
        plants = dict(Plant.objects.filter(pk__in={x.plant_id for x in recent}).values_list("id", "name"))
        names = user_names({x.user_id for x in recent})
        for load in recent:
            load.plant_name = plants.get(load.plant_id, "—")
            load.user_name = names.get(load.user_id, "—")
        return recent, loads.count()

    def activate(self, version: StructureVersion) -> StructureVersion | None:
        with transaction.atomic():
            previous = self.deactivate(version.category_id)
            version.is_current = True
            version.save(update_fields=["is_current"])
        return previous

    def deactivate(self, category_id: int) -> StructureVersion | None:
        current = self.current_version(category_id)
        if current is not None:
            current.is_current = False
            current.save(update_fields=["is_current"])
        return current

    def analyses(self, category_id: int, only_active: bool = True):
        analyses = Analysis.objects.filter(category_id=category_id)
        return analyses.filter(is_active=True) if only_active else analyses

    def columns(self, version: StructureVersion):
        return StructureColumn.objects.filter(version=version).order_by("order", "id")

    def column_counts(self, version_ids: list[int]) -> dict[int, dict[str, int]]:
        rows = (
            StructureColumn.objects.filter(version_id__in=version_ids)
            .values("version_id")
            .annotate(total=Count("id"), required=Count("id", filter=Q(required=True)))
        )
        return {r["version_id"]: {"total": r["total"], "required": r["required"]} for r in rows}

    @transaction.atomic
    def create_draft(
        self, category: Category, base: StructureVersion | None, user_id: int
    ) -> StructureVersion:
        number = (StructureVersion.objects.filter(category=category).aggregate(n=Max("number"))["n"] or 0) + 1
        draft = StructureVersion.objects.create(
            category=category,
            number=number,
            is_current=False,
            sheet_name=base.sheet_name if base else None,
            header_row=base.header_row if base else 1,
            created_by=user_id,
        )
        if base is not None:
            StructureColumn.objects.bulk_create(
                StructureColumn(
                    version=draft,
                    name=c.name,
                    order=c.order,
                    data_type=c.data_type,
                    required=c.required,
                    role=c.role,
                    powerbi_name=c.powerbi_name,
                )
                for c in self.columns(base)
            )
        return draft

    def save_settings(self, version: StructureVersion, **fields) -> None:
        for field, value in fields.items():
            setattr(version, field, value)
        version.save(update_fields=list(fields))

    def name_taken(self, version: StructureVersion, name: str, exclude_id=None) -> bool:
        columns = StructureColumn.objects.filter(version=version, name__iexact=name)
        if exclude_id:
            columns = columns.exclude(pk=exclude_id)
        return columns.exists()

    def role_taken(self, version: StructureVersion, role: str, exclude_id=None) -> StructureColumn | None:
        columns = StructureColumn.objects.filter(version=version, role=role)
        if exclude_id:
            columns = columns.exclude(pk=exclude_id)
        return columns.first()

    def add_column(self, version: StructureVersion, **fields) -> StructureColumn:
        last = StructureColumn.objects.filter(version=version).aggregate(n=Max("order"))["n"] or 0
        return StructureColumn.objects.create(version=version, order=last + 1, **fields)

    def update_column(self, column: StructureColumn, **fields) -> None:
        for field, value in fields.items():
            setattr(column, field, value)
        column.save()

    def set_data_type(self, version: StructureVersion, column_ids: list[int], data_type: str) -> list[str]:
        """Cambia el tipo de varias columnas y devuelve los nombres de las que cambiaron."""
        columns = self.columns(version).filter(pk__in=column_ids).exclude(data_type=data_type)
        names = list(columns.values_list("name", flat=True))
        columns.update(data_type=data_type)
        return names

    @transaction.atomic
    def replace_columns(self, version: StructureVersion, columns: list[dict]) -> None:
        StructureColumn.objects.filter(version=version).delete()
        StructureColumn.objects.bulk_create(
            StructureColumn(version=version, order=order, **fields)
            for order, fields in enumerate(columns, start=1)
        )

    @transaction.atomic
    def delete_column(self, column: StructureColumn) -> None:
        version = column.version
        column.delete()
        self.renumber(version)

    @transaction.atomic
    def move_column(self, column: StructureColumn, offset: int) -> None:
        columns = list(self.columns(column.version))
        index = next(i for i, c in enumerate(columns) if c.pk == column.pk)
        target = index + offset
        if 0 <= target < len(columns):
            columns[index], columns[target] = columns[target], columns[index]
            self._save_order(columns)

    def renumber(self, version: StructureVersion) -> None:
        self._save_order(list(self.columns(version)))

    def _save_order(self, columns: list[StructureColumn]) -> None:
        for position, column in enumerate(columns, start=1):
            if column.order != position:
                column.order = position
                column.save(update_fields=["order"])

    @transaction.atomic
    def publish(self, draft: StructureVersion, user_id: int, published_at) -> StructureVersion | None:
        previous = self.current_version(draft.category_id)
        if previous is not None:
            # Primero se retira la vigente: el índice único solo permite una por categoría.
            previous.is_current = False
            previous.save(update_fields=["is_current"])
        draft.is_current = True
        draft.published_at = published_at
        draft.published_by = user_id
        draft.save(update_fields=["is_current", "published_at", "published_by"])
        return previous

    @transaction.atomic
    def delete_draft(self, draft: StructureVersion) -> None:
        StructureColumn.objects.filter(version=draft).delete()
        draft.delete()

    def save_analysis(self, analysis: Analysis | None, category: Category, **fields) -> Analysis:
        if analysis is None:
            fields.setdefault("is_pathogen", is_common_pathogen(fields["name"]))
            return Analysis.objects.create(category=category, **fields)
        for field, value in fields.items():
            setattr(analysis, field, value)
        analysis.save()
        return analysis

    def analysis_name_taken(self, category: Category, name: str, exclude_id=None) -> bool:
        analyses = Analysis.objects.filter(category=category, name__iexact=name)
        if exclude_id:
            analyses = analyses.exclude(pk=exclude_id)
        return analyses.exists()
