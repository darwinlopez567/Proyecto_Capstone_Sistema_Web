from django.utils import timezone

from apps.access.models import UnlockRequest
from core.repositories import BaseRepository


class UnlockRequestRepository(BaseRepository[UnlockRequest]):
    model = UnlockRequest

    def pending_for(self, user) -> UnlockRequest | None:
        return self.model.objects.filter(user=user, status=UnlockRequest.Status.PENDING).first()

    def close_pending(self, user, admin) -> None:
        self.model.objects.filter(user=user, status=UnlockRequest.Status.PENDING).update(
            status=UnlockRequest.Status.ATTENDED, resolved_at=timezone.now(), resolved_by=admin
        )

    def reject(self, request: UnlockRequest, admin) -> None:
        request.status = UnlockRequest.Status.REJECTED
        request.resolved_at = timezone.now()
        request.resolved_by = admin
        request.save(update_fields=["status", "resolved_at", "resolved_by"])
