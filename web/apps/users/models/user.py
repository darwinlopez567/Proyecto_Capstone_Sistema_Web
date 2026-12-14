# Usuario del sistema: ingresa con su correo y tiene un rol y una planta.

from django.contrib.auth.base_user import AbstractBaseUser
from django.contrib.auth.models import PermissionsMixin
from django.db import models
from django.utils import timezone

from core.permissions import Role

from .manager import UserManager


class User(AbstractBaseUser, PermissionsMixin):
    email = models.EmailField("correo electrónico", unique=True)
    first_name = models.CharField("nombres", max_length=80)
    last_name = models.CharField("apellidos", max_length=80)
    role = models.CharField("rol", max_length=20, choices=Role.choices, default=Role.PLANT_USER)
    plant_id = models.IntegerField("planta", null=True, blank=True)
    is_active = models.BooleanField("activo", default=True)
    is_staff = models.BooleanField("acceso al panel técnico", default=False)
    must_change_password = models.BooleanField("debe cambiar la contraseña", default=True)
    failed_login_attempts = models.PositiveSmallIntegerField("intentos fallidos", default=0)
    locked_at = models.DateTimeField("bloqueado desde", null=True, blank=True)
    password_changed_at = models.DateTimeField("último cambio de contraseña", null=True, blank=True)
    date_joined = models.DateTimeField("fecha de registro", default=timezone.now)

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

    def get_full_name(self):
        return self.full_name

    def get_short_name(self):
        return self.first_name
