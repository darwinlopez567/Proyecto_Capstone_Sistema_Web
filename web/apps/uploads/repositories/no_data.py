from django.db.models import Exists, OuterRef
from django.utils import timezone

from apps.uploads.models import LoadRow, NoDataPeriod
from core.permissions import Role


class NoDataRepository:
    def visible_to(self, user):
        """Periodos de las plantas y categorías del usuario. has_data indica si después llegaron datos."""
        rows = LoadRow.objects.filter(
            load__plant_id=OuterRef("plant_id"),
            load__category_id=OuterRef("category_id"),
            load__is_current=True,
            is_current=True,
            is_valid=True,
            sampled_on__range=(OuterRef("period_start"), OuterRef("period_end")),
        )
        periods = NoDataPeriod.objects.select_related("plant", "category", "user")
        periods = periods.annotate(has_data=Exists(rows))
        allowed = user.allowed_plant_ids()
        if allowed is not None:
            periods = periods.filter(plant_id__in=allowed)
        if user.role == Role.PLANT_USER:
            periods = periods.filter(category_id__in=user.categories.values("pk"))
        return periods

    def create(self, plant_ids: list[int], **fields) -> list[NoDataPeriod]:
        return [NoDataPeriod.objects.create(plant_id=plant_id, **fields) for plant_id in plant_ids]

    def cancel(self, period: NoDataPeriod, user_id: int) -> bool:
        """Conserva el registro. Devuelve False si otra persona ya lo había anulado."""
        active = NoDataPeriod.objects.filter(pk=period.pk, cancelled_at__isnull=True)
        return bool(active.update(cancelled_at=timezone.now(), cancelled_by_id=user_id))
