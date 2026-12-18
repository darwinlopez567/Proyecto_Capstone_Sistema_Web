# Consultas y cambios de la tabla de límites (config.limite).

from apps.rules.models import Limit, Product
from apps.structures.models import Analysis


class LimitRepository:
    def analyses(self, category_id: int):
        return Analysis.objects.filter(category_id=category_id).order_by("-is_active", "name")

    def limits(self, category_id: int):
        return Limit.objects.filter(analysis__category_id=category_id).select_related("analysis", "product")

    def products(self):
        return Product.objects.filter(is_active=True)

    def overlapping(self, analysis_id: int, product_id: int | None, valid_from, valid_to, exclude_id=None):
        """Límites del mismo análisis y producto cuyas fechas se cruzan con las indicadas."""
        limits = Limit.objects.filter(analysis_id=analysis_id, product_id=product_id)
        if exclude_id:
            limits = limits.exclude(pk=exclude_id)
        if valid_to is not None:
            limits = limits.filter(valid_from__lte=valid_to)
        return [x for x in limits if x.valid_to is None or x.valid_to >= valid_from]

    def save(self, limit: Limit | None, **fields) -> Limit:
        if limit is None:
            return Limit.objects.create(**fields)
        for name, value in fields.items():
            setattr(limit, name, value)
        limit.save()
        return limit

    def delete(self, limit: Limit) -> None:
        limit.delete()
