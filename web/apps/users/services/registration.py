# Registro de usuarios: crea la cuenta con contraseña temporal, envía el correo
# de bienvenida y deja la acción en la bitácora.

from dataclasses import dataclass

from django.db import transaction

from apps.users.repositories import UserRepository
from core.interfaces import AuditLogger
from core.module_permissions import describe as describe_permissions
from core.module_permissions import normalize, role_defaults
from core.permissions import Role
from core.services import queue_email

from .temporary_password import generate_temporary_password
from .user_audit import log_user_action

# Roles que trabajan con una sola planta.
PLANT_SCOPED_ROLES = {Role.PLANT_USER, Role.PLANT_MANAGER}


@dataclass(frozen=True)
class NewUser:
    first_name: str
    last_name: str
    email: str
    role: str
    plant: object | None = None
    categories: tuple = ()
    permissions: dict | None = None


def describe(user, plant_name: str | None, categories) -> dict:
    """Datos del usuario tal como se guardan en la bitácora."""
    return {
        "Correo": user.email,
        "Nombre": user.full_name,
        "Rol": user.get_role_display(),
        "Planta": plant_name or "Todas",
        "Categorías": ", ".join(sorted(c.name for c in categories)) or "—",
    }


class RegistrationService:
    def __init__(self, users: UserRepository, audit: AuditLogger):
        self.users = users
        self.audit = audit

    @transaction.atomic
    def register(self, data: NewUser, admin, login_url: str):
        password = generate_temporary_password()
        scoped = data.role in PLANT_SCOPED_ROLES
        user = self.users.create(
            password=password,
            categories=data.categories if scoped else [],
            email=data.email.strip().lower(),
            first_name=data.first_name.strip(),
            last_name=data.last_name.strip(),
            role=data.role,
            plant_id=data.plant.pk if scoped and data.plant else None,
        )
        if data.role != Role.ADMIN:
            self.users.set_permissions(
                user,
                normalize(data.permissions if data.permissions is not None else role_defaults(data.role)),
            )
        context = {"user": user, "password": password, "login_url": login_url}
        queue_email([user.email], "Bienvenido al Sistema de Calidad", "welcome_user", context)
        plant_name = data.plant.name if scoped and data.plant else None
        details = describe(user, plant_name, user.categories.all())
        if data.role != Role.ADMIN:
            details |= describe_permissions(user.permissions_by_module())
        log_user_action(self.audit, admin, "crear_usuario", user, new=details)
        return user, password
