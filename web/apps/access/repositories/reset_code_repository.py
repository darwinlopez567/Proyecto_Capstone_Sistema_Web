from django.utils import timezone

from apps.access.models import PasswordResetCode
from core.repositories import BaseRepository


class ResetCodeRepository(BaseRepository[PasswordResetCode]):
    model = PasswordResetCode

    def latest_active(self, user) -> PasswordResetCode | None:
        now = timezone.now()
        return self.model.objects.filter(user=user, used_at__isnull=True, expires_at__gt=now).first()

    def latest(self, user) -> PasswordResetCode | None:
        return self.model.objects.filter(user=user).first()

    def invalidate_all(self, user) -> None:
        self.model.objects.filter(user=user, used_at__isnull=True).update(used_at=timezone.now())

    def mark_used(self, code: PasswordResetCode) -> None:
        code.used_at = timezone.now()
        code.save(update_fields=["used_at"])

    def register_attempt(self, code: PasswordResetCode) -> int:
        code.attempts += 1
        code.save(update_fields=["attempts"])
        return code.attempts
