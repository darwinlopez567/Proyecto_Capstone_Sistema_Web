# Usuario del sistema: ingresa con su correo y tiene un rol y sus plantas.

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone

from core.module_permissions import Action, role_defaults
from core.permissions import Role

from .manager import UserManager


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField("correo electrónico", unique=True)
    first_name = models.CharField("nombres", max_length=80)
    last_name = models.CharField("apellidos", max_length=80)
    role = models.CharField("rol", max_length=20, choices=Role.choices, default=Role.PLANT_USER)
    is_active = models.BooleanField("activo", default=True)
    is_staff = models.BooleanField("acceso al panel técnico", default=False)
    must_change_password = models.BooleanField("debe cambiar la contraseña", default=True)
    failed_login_attempts = models.PositiveSmallIntegerField("intentos fallidos", default=0)
    locked_at = models.DateTimeField("bloqueado desde", null=True, blank=True)
    password_changed_at = models.DateTimeField("último cambio de contraseña", null=True, blank=True)
    date_joined = models.DateTimeField("fecha de registro", default=timezone.now)
    plants = models.ManyToManyField(
        "core.Plant", through="users.UserPlant", blank=True, related_name="+", verbose_name="plantas"
    )
    categories = models.ManyToManyField(
        "core.Category", through="users.UserCategory", blank=True, related_name="+", verbose_name="categorías"
    )

    objects = UserManager()

    USERNAME_FIELD = "email"
    EMAIL_FIELD = "email"
    REQUIRED_FIELDS = ["first_name", "last_name"]

    class Meta:
        db_table = "usuario"
        verbose_name = "usuario"
        verbose_name_plural = "usuarios"
        ordering = ["email"]

    def __str__(self):
        return self.email

    @property
    def full_name(self) -> str:
        return f"{self.first_name} {self.last_name}".strip() or self.email

    @property
    def initials(self) -> str:
        letters = (self.first_name[:1] + self.last_name[:1]).upper()
        return letters or self.email[:2].upper()

    @property
    def is_locked(self) -> bool:
        return self.locked_at is not None

    @property
    def is_pending_first_login(self) -> bool:
        return self.must_change_password and self.last_login is None

    @property
    def status(self) -> tuple[str, str]:
        """Estado visible en la lista de usuarios y el color de su etiqueta."""
        if not self.is_active:
            return "Inactivo", "purple"
        if self.is_locked:
            return "Bloqueado", "red"
        if self.is_pending_first_login:
            return "Primer ingreso pendiente", "amber"
        return "Activo", "green"

    def permissions_by_module(self) -> dict[str, set[str]]:
        """Permisos efectivos: los guardados, o los del rol si aún no tiene ninguno."""
        if not hasattr(self, "_permissions_cache"):
            if self.role == Role.ADMIN:
                permissions = role_defaults(Role.ADMIN)
            else:
                rows = list(self.module_permissions.all())
                permissions = (
                    {row.module: row.actions() for row in rows} if rows else role_defaults(self.role)
                )
            self._permissions_cache = permissions
        return self._permissions_cache

    def has_module_permission(self, module: str, action: str = Action.VIEW) -> bool:
        return self.is_active and action in self.permissions_by_module().get(module, set())

    def allowed_plant_ids(self) -> set[int] | None:
        """Plantas que puede ver; None significa todas."""
        if self.role in (Role.ADMIN, Role.GENERAL_MANAGER):
            return None
        if not hasattr(self, "_plant_ids_cache"):
            self._plant_ids_cache = set(self.plants.values_list("pk", flat=True))
        return self._plant_ids_cache

    def can_access_plant(self, plant_id: int) -> bool:
        allowed = self.allowed_plant_ids()
        return allowed is None or plant_id in allowed

    def can_access_category(self, plant_id: int, category_id: int) -> bool:
        if not self.can_access_plant(plant_id):
            return False
        if self.role != Role.PLANT_USER:
            return True
        return self.categories.filter(pk=category_id).exists()

    def get_full_name(self):
        return self.full_name

    def get_short_name(self):
        return self.first_name
