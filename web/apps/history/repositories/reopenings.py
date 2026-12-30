from datetime import date

from django.utils import timezone

from apps.history.models import ReopeningRequest
from core.permissions import Role

Status = ReopeningRequest.Status


class ReopeningRepository:
    def visible_to(self, user):
        """Solicitudes de las plantas y categorías del usuario."""
        requests = ReopeningRequest.objects.select_related("plant", "category", "user", "resolved_by")
        allowed = user.allowed_plant_ids()
        if allowed is not None:
            requests = requests.filter(plant_id__in=allowed)
        if user.role == Role.PLANT_USER:
            requests = requests.filter(category_id__in=user.categories.values("pk"))
        return requests

    def pending(self) -> set[tuple[int, int, date]]:
        """Planta, categoría e inicio de los periodos que ya tienen una solicitud sin responder."""
        requests = ReopeningRequest.objects.filter(status=Status.PENDING)
        return set(requests.values_list("plant_id", "category_id", "period_start"))

    def pending_starts(self, plant_id: int, category_id: int) -> set[date]:
        """Inicio de los periodos de una planta y categoría que esperan respuesta."""
        requests = ReopeningRequest.objects.filter(
            plant_id=plant_id, category_id=category_id, status=Status.PENDING
        )
        return set(requests.values_list("period_start", flat=True))

    def create(self, **fields) -> ReopeningRequest:
        return ReopeningRequest.objects.create(**fields)

    def pending_count(self) -> int:
        return ReopeningRequest.objects.filter(status=Status.PENDING).count()

    def resolve(self, request: ReopeningRequest, status: str, user_id: int, **answer) -> bool:
        """Cierra la solicitud. Devuelve False si otra persona ya la había respondido."""
        pending = ReopeningRequest.objects.filter(pk=request.pk, status=Status.PENDING)
        return bool(
            pending.update(status=status, resolved_at=timezone.now(), resolved_by_id=user_id, **answer)
        )
