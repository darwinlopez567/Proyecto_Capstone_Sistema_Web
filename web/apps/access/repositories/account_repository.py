# Acceso a datos de las cuentas que usa el módulo de acceso.

from django.contrib.auth import get_user_model
from django.db.models import F
from django.utils import timezone

from core.permissions import Role
from core.repositories import BaseRepository


class AccountRepository(BaseRepository):
    model = get_user_model()

    def get_by_email(self, email: str):
        return self.model.objects.filter(email__iexact=email.strip()).first()

    def register_failed_attempt(self, user) -> int:
        self.model.objects.filter(pk=user.pk).update(failed_login_attempts=F("failed_login_attempts") + 1)
        user.refresh_from_db(fields=["failed_login_attempts"])
        return user.failed_login_attempts

    def lock(self, user) -> None:
        user.locked_at = timezone.now()
        user.save(update_fields=["locked_at"])

    def unlock(self, user) -> None:
        user.locked_at = None
        user.failed_login_attempts = 0
        user.save(update_fields=["locked_at", "failed_login_attempts"])

    def register_success(self, user) -> None:
        user.failed_login_attempts = 0
        user.last_login = timezone.now()
        user.save(update_fields=["failed_login_attempts", "last_login"])

    def set_password(self, user, password: str) -> None:
        user.set_password(password)
        user.must_change_password = False
        user.password_changed_at = timezone.now()
        user.save(update_fields=["password", "must_change_password", "password_changed_at"])

    def admin_emails(self) -> list[str]:
        admins = self.model.objects.filter(role=Role.ADMIN, is_active=True)
        return list(admins.values_list("email", flat=True))
