# Qué plantas y categorías puede ver el usuario en los indicadores.

from dataclasses import dataclass

from core.models import Category, Plant
from core.permissions import Role


@dataclass(frozen=True)
class Scope:
    plant_ids: frozenset[int] | None  # None: todas
    categories: dict[int, str]
    plants: dict[int, str]

    @property
    def category_ids(self) -> list[int]:
        return list(self.categories)


def indicator_scope(user) -> Scope:
    """Los índices de calidad y de costos no tienen C/NC, por eso no entran."""
    categories = Category.objects.filter(kind=Category.Kind.COMPLIANCE)
    if user.role == Role.PLANT_USER:
        categories = categories.filter(pk__in=user.categories.values("pk"))
    allowed = user.allowed_plant_ids()
    plants = Plant.objects.all() if allowed is None else Plant.objects.filter(pk__in=allowed)
    return Scope(
        None if allowed is None else frozenset(allowed),
        dict(categories.values_list("pk", "name")),
        dict(plants.values_list("pk", "name")),
    )
