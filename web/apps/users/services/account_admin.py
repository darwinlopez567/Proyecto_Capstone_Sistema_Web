# Acciones del administrador sobre una cuenta: editar, activar o desactivar,
# desbloquear y asignar una nueva contraseña temporal.

from django.db import transaction

from apps.access.services.unlock import UnlockService
from apps.users.repositories import UserRepository
from core.interfaces import AuditLogger
from core.module_permissions import role_defaults
from core.permissions import Role
from core.revert import snapshot
from core.services import queue_email

from .registration import PLANT_SCOPED_ROLES
from .temporary_password import generate_temporary_password
from .user_audit import log_user_action

UNLOCK_REASON = "El administrador desbloqueó su cuenta y le asignó una nueva contraseña temporal."
RESEND_REASON = "El administrador le asignó una nueva contraseña temporal."


class AccountActionError(Exception):
    """Acción no permitida; el mensaje se muestra al administrador."""


def _data(user) -> dict:
    return {
        "Nombres": user.first_name,
        "Apellidos": user.last_name,
        "Correo": user.email,
        "Rol": user.get_role_display(),
    }


class AccountAdminService:
    def __init__(self, users: UserRepository, unlocks: UnlockService, audit: AuditLogger):
        self.users = users
        self.unlocks = unlocks
        self.audit = audit

    @transaction.atomic
    def update(self, user, admin, first_name: str, last_name: str, email: str, role: str) -> bool:
        """Guarda los datos; si cambia el rol, los permisos vuelven a los del nuevo rol.
        Devuelve True cuando el nuevo rol necesita que se le asignen plantas."""
        if role != user.role:
            self._check_admin_removal(user, admin, "cambiar el rol de")
        before = _data(user)
        state = snapshot("usuario", user.pk)
        role_changed = role != user.role
        user.first_name, user.last_name, user.email, user.role = first_name, last_name, email, role
        user.save(update_fields=["first_name", "last_name", "email", "role"])
        if role_changed:
            self.users.set_permissions(user, {} if role == Role.ADMIN else role_defaults(role))
            if role not in PLANT_SCOPED_ROLES:
                self.users.set_scope(user, [], [])
        after = _data(user)
        if before != after:
            log_user_action(self.audit, admin, "editar_usuario", user, before, after, before=state)
        return role_changed and role in PLANT_SCOPED_ROLES and not user.plants.exists()

    def set_active(self, user, admin, active: bool) -> None:
        if user.is_active == active:
            return
        if not active:
            self._check_admin_removal(user, admin, "desactivar")
        state = snapshot("usuario", user.pk)
        self.users.set_active(user, active)
        action = "activar_usuario" if active else "desactivar_usuario"
        log_user_action(self.audit, admin, action, user, before=state)

    @transaction.atomic
    def unlock(self, user, admin, login_url: str) -> str:
        self.unlocks.unlock(user, admin)
        return self._assign_temporary_password(user, admin, login_url, UNLOCK_REASON)

    def reject_unlock(self, request, admin) -> None:
        self.unlocks.reject(request, admin)

    @transaction.atomic
    def resend_password(self, user, admin, login_url: str) -> str:
        if not user.is_active:
            raise AccountActionError("No se puede enviar una contraseña a un usuario inactivo.")
        password = self._assign_temporary_password(user, admin, login_url, RESEND_REASON)
        log_user_action(self.audit, admin, "reenviar_contrasena", user)
        return password

    def _assign_temporary_password(self, user, admin, login_url: str, reason: str) -> str:
        password = generate_temporary_password()
        self.users.set_temporary_password(user, password)
        context = {"user": user, "password": password, "login_url": login_url, "reason": reason}
        queue_email([user.email], "Nueva contraseña temporal", "temporary_password", context)
        return password

    def _check_admin_removal(self, user, admin, action: str) -> None:
        if user.pk == admin.pk:
            raise AccountActionError(f"No puede {action} su propia cuenta.")
        if user.role == Role.ADMIN and self.users.active_admin_count() <= 1:
            raise AccountActionError("Debe quedar al menos un administrador activo en el sistema.")
