# Consultas y cambios de las versiones de reglas por categoría (HU-11, HU-12, HU-13).

from django.db import transaction
from django.db.models import Count, Max, Q

from apps.rules.models import Rule, RuleVersion
from apps.structures.repositories.structure_repository import user_names
from apps.uploads.models import Load
from core.models import Category


class RuleRepository:
    def categories_overview(self):
        return Category.objects.annotate(
            current_number=Max("rule_versions__number", filter=Q(rule_versions__is_current=True)),
            draft_count=Count("rule_versions", filter=Q(rule_versions__published_at__isnull=True)),
        ).order_by("-is_active", "name")

    def current_version(self, category_id: int) -> RuleVersion | None:
        return RuleVersion.objects.filter(category_id=category_id, is_current=True).first()

    def draft(self, category_id: int) -> RuleVersion | None:
        return RuleVersion.objects.filter(category_id=category_id, published_at__isnull=True).first()

    def latest_published(self, category_id: int) -> RuleVersion | None:
        versions = RuleVersion.objects.filter(category_id=category_id, published_at__isnull=False)
        return versions.order_by("-is_current", "-number").first()

    def version(self, category_id: int, number: int) -> RuleVersion | None:
        return RuleVersion.objects.filter(category_id=category_id, number=number).first()

    def rules(self, version: RuleVersion):
        return Rule.objects.filter(version=version).order_by("id")

    def rule_counts(self, version_ids: list[int]) -> dict[int, dict[str, int]]:
        rows = (
            Rule.objects.filter(version_id__in=version_ids)
            .values("version_id")
            .annotate(
                total=Count("id", filter=Q(is_active=True)),
                errors=Count("id", filter=Q(is_active=True, severity="ERROR")),
            )
        )
        return {
            r["version_id"]: {
                "total": r["total"],
                "errors": r["errors"],
                "warnings": r["total"] - r["errors"],
            }
            for r in rows
        }

    def history(self, category_id: int) -> list[RuleVersion]:
        """Versiones con su número de reglas, cargas y quién las publicó."""
        versions = list(
            RuleVersion.objects.filter(category_id=category_id).annotate(
                rule_count=Count("rules", filter=Q(rules__is_active=True))
            )
        )
        loads = dict(
            Load.objects.filter(rule_version_id__in=[v.pk for v in versions])
            .values("rule_version_id")
            .annotate(total=Count("id"))
            .values_list("rule_version_id", "total")
        )
        names = user_names({v.published_by or v.created_by for v in versions} - {None})
        for version in versions:
            version.load_count = loads.get(version.pk, 0)
            version.author = names.get(version.published_by or version.created_by, "")
        return versions

    @transaction.atomic
    def create_draft(self, category: Category, base: RuleVersion | None, user_id: int) -> RuleVersion:
        number = (RuleVersion.objects.filter(category=category).aggregate(n=Max("number"))["n"] or 0) + 1
        draft = RuleVersion.objects.create(category=category, number=number, created_by=user_id)
        if base is not None:
            Rule.objects.bulk_create(
                Rule(
                    version=draft,
                    rule_type=r.rule_type,
                    columns=r.columns,
                    params=r.params,
                    severity=r.severity,
                    message=r.message,
                    is_active=r.is_active,
                )
                for r in self.rules(base)
            )
        return draft

    def save_rule(self, rule: Rule | None, version: RuleVersion, **fields) -> Rule:
        if rule is None:
            return Rule.objects.create(version=version, **fields)
        for name, value in fields.items():
            setattr(rule, name, value)
        rule.save()
        return rule

    def delete_rule(self, rule: Rule) -> None:
        rule.delete()

    def save_notes(self, version: RuleVersion, notes: str) -> None:
        version.notes = notes
        version.save(update_fields=["notes"])

    @transaction.atomic
    def publish(self, draft: RuleVersion, user_id: int, published_at) -> RuleVersion | None:
        previous = self.deactivate(draft.category_id)
        draft.is_current = True
        draft.published_at = published_at
        draft.published_by = user_id
        draft.save(update_fields=["is_current", "published_at", "published_by"])
        return previous

    @transaction.atomic
    def activate(self, version: RuleVersion) -> RuleVersion | None:
        previous = self.deactivate(version.category_id)
        version.is_current = True
        version.save(update_fields=["is_current"])
        return previous

    def deactivate(self, category_id: int) -> RuleVersion | None:
        # Primero se retira la vigente: el índice único solo permite una por categoría.
        current = self.current_version(category_id)
        if current is not None:
            current.is_current = False
            current.save(update_fields=["is_current"])
        return current

    @transaction.atomic
    def delete_draft(self, draft: RuleVersion) -> None:
        Rule.objects.filter(version=draft).delete()
        draft.delete()
