# Acceso a la bitácora: solo inserción y consulta.

from django.contrib.auth import get_user_model

from apps.audit.models import AuditLog
from core.repositories import BaseRepository


class AuditLogRepository(BaseRepository[AuditLog]):
    model = AuditLog

    def search(self, user_id=None, module=None, action=None, date_from=None, date_to=None):
        entries = self.model.objects.all()
        if user_id:
            entries = entries.filter(user_id=user_id)
        if module:
            entries = entries.filter(module=module)
        if action:
            entries = entries.filter(action=action)
        if date_from:
            entries = entries.filter(created_at__date__gte=date_from)
        if date_to:
            entries = entries.filter(created_at__date__lte=date_to)
        return entries

    def used_actions(self) -> list[str]:
        return list(self.model.objects.order_by("action").values_list("action", flat=True).distinct())

    def email_of(self, user_id: int) -> str | None:
        return get_user_model().objects.filter(pk=user_id).values_list("email", flat=True).first()
