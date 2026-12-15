# Acceso a datos de los usuarios para el módulo de administración.

from django.contrib.auth import get_user_model
from django.db.models import Q

from apps.access.models import UnlockRequest
from core.repositories import BaseRepository


class UserRepository(BaseRepository):
    model = get_user_model()

    def email_exists(self, email: str, exclude_id=None) -> bool:
        users = self.model.objects.filter(email__iexact=email.strip())
        if exclude_id:
            users = users.exclude(pk=exclude_id)
        return users.exists()

    def create(self, password: str, categories, **fields):
        user = self.model.objects.create_user(password=password, must_change_password=True, **fields)
        user.categories.set(categories)
        return user

    def search(self, text="", role="", status=""):
        users = self.model.objects.all()
        if text:
            users = users.filter(
                Q(email__icontains=text) | Q(first_name__icontains=text) | Q(last_name__icontains=text)
            )
        if role:
            users = users.filter(role=role)
        return users.filter(**self.STATUS_FILTERS[status]) if status in self.STATUS_FILTERS else users

    STATUS_FILTERS = {
        "activo": {"is_active": True, "locked_at__isnull": True},
        "bloqueado": {"is_active": True, "locked_at__isnull": False},
        "pendiente": {"is_active": True, "must_change_password": True, "last_login__isnull": True},
        "inactivo": {"is_active": False},
    }

    def stats(self) -> dict:
        active = self.model.objects.filter(is_active=True)
        return {
            "active": active.count(),
            "pending": active.filter(**self.STATUS_FILTERS["pendiente"]).count(),
            "locked": active.filter(locked_at__isnull=False).count(),
            "unlock_requests": UnlockRequest.objects.filter(status=UnlockRequest.Status.PENDING).count(),
        }

    def pending_unlock_requests(self):
        pending = UnlockRequest.objects.filter(status=UnlockRequest.Status.PENDING)
        return pending.select_related("user").order_by("created_at")
