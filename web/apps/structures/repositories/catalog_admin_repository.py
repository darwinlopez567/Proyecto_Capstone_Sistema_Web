# Acceso a datos de los catálogos para su administración (HU-41).

from collections import Counter

from django.contrib.auth import get_user_model
from django.db import transaction

from apps.uploads.models import Load
from apps.users.models import UserCategory
from core.models import Category, Plant, PlantCategory


class CatalogAdminRepository:
    def name_exists(self, model, name: str, exclude_id=None) -> bool:
        items = model.objects.filter(name__iexact=name)
        if exclude_id:
            items = items.exclude(pk=exclude_id)
        return items.exists()

    def search(self, model, text: str = "", status: str = ""):
        items = model.objects.all()
        if text:
            items = items.filter(name__icontains=text)
        if status == "activos":
            items = items.filter(is_active=True)
        elif status == "inactivos":
            items = items.filter(is_active=False)
        return items

    def stats(self, model) -> dict:
        total = model.objects.count()
        active = model.objects.filter(is_active=True).count()
        return {"total": total, "active": active, "inactive": total - active}

    def categories_for_plant_form(self, plant=None):
        categories = Category.objects.filter(is_active=True)
        if plant is not None:
            linked = PlantCategory.objects.filter(plant=plant).values_list("category_id", flat=True)
            categories = Category.objects.filter(is_active=True) | Category.objects.filter(
                pk__in=list(linked)
            )
        return categories.distinct().order_by("name")

    def plant_category_ids(self, plant) -> list[int]:
        return list(PlantCategory.objects.filter(plant=plant).values_list("category_id", flat=True))

    def plant_category_names(self, plant) -> list[str]:
        ids = self.plant_category_ids(plant)
        return list(Category.objects.filter(pk__in=ids).order_by("name").values_list("name", flat=True))

    @transaction.atomic
    def save(self, model, item, values: dict):
        values = dict(values)
        categories = values.pop("categories", None)
        if item is None:
            item = model.objects.create(**values)
        else:
            for field, value in values.items():
                setattr(item, field, value)
            item.save()
        if categories is not None and isinstance(item, Plant):
            PlantCategory.objects.filter(plant=item).delete()
            PlantCategory.objects.bulk_create(PlantCategory(plant=item, category=c) for c in categories)
        return item

    def set_active(self, item, active: bool) -> None:
        item.is_active = active
        item.save(update_fields=["is_active"])

    def usage(self, item) -> dict[str, int]:
        """Cuánto depende el sistema del elemento: usuarios activos, cargas y relaciones."""
        users = get_user_model().objects.filter(is_active=True)
        if isinstance(item, Plant):
            return {
                "active_users": users.filter(plant_id=item.pk).count(),
                "loads": Load.objects.filter(plant_id=item.pk).count(),
            }
        if isinstance(item, Category):
            user_ids = UserCategory.objects.filter(category_id=item.pk).values_list("user_id", flat=True)
            return {
                "active_users": users.filter(pk__in=list(user_ids)).count(),
                "loads": Load.objects.filter(category_id=item.pk).count(),
                "plants": PlantCategory.objects.filter(category_id=item.pk).count(),
            }
        return {}

    def plant_summary(self) -> dict[int, dict[str, int]]:
        categories = Counter(PlantCategory.objects.values_list("plant_id", flat=True))
        users = Counter(
            get_user_model()
            .objects.filter(is_active=True, plant_id__isnull=False)
            .values_list("plant_id", flat=True)
        )
        plant_ids = set(categories) | set(users)
        return {pk: {"categories": categories[pk], "users": users[pk]} for pk in plant_ids}

    def category_summary(self) -> dict[int, dict[str, int]]:
        plants = Counter(PlantCategory.objects.values_list("category_id", flat=True))
        return {pk: {"plants": count} for pk, count in plants.items()}
