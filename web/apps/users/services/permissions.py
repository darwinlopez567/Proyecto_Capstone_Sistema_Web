# Cambio del alcance de datos y de los permisos por módulo de un usuario.

from django.db import transaction

from apps.users.repositories import UserRepository
from core.interfaces import AuditLogger
from core.module_permissions import describe as describe_permissions
from core.module_permissions import normalize
from core.permissions import Role
from core.revert import snapshot as revert_snapshot

from .registration import plants_text
from .user_audit import log_user_action


def snapshot(user, plant_names) -> dict:
    categories = ", ".join(sorted(c.name for c in user.categories.all())) or "—"
    data = {"Plantas": plants_text(plant_names), "Categorías": categories}
    if user.role != Role.ADMIN:
        data |= describe_permissions(user.permissions_by_module())
    return data


class PermissionService:
    def __init__(self, users: UserRepository, audit: AuditLogger):
        self.users = users
        self.audit = audit

    @transaction.atomic
    def update(self, user, admin, plants, categories, permissions: dict[str, set[str]]) -> bool:
        """Guarda los cambios y los registra en la bitácora. Devuelve False si no había cambios."""
        before = snapshot(user, self.users.plant_names(user))
        state = revert_snapshot("usuario", user.pk)
        self.users.set_scope(user, plants, categories)
        if user.role != Role.ADMIN:
            self.users.set_permissions(user, normalize(permissions))
        after = snapshot(user, self.users.plant_names(user))
        if before == after:
            return False
        log_user_action(self.audit, admin, "cambiar_permisos", user, before, after, before=state)
        return True
