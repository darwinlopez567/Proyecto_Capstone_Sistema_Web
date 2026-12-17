# Consultas y cambios de las estructuras por categoría (HU-08). Otros módulos
# (reglas, cargas) usan current_version, current_columns y analyses.

from django.db import transaction
from django.db.models import Count, Max, Q

from apps.structures.models import Analysis, StructureColumn, StructureVersion
from core.models import Category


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
