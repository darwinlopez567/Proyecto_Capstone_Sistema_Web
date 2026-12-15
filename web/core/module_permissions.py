# Permisos por módulo (HU-06): qué acciones existen en cada módulo y cuáles
# recibe cada rol al crearse el usuario. El administrador puede ampliarlos.

from django.db import models

from core.modules import Module
from core.permissions import Role


class Action(models.TextChoices):
    VIEW = "ver", "Ver"
    EXECUTE = "ejecutar", "Ejecutar"
    CONFIGURE = "configurar", "Configurar"


V, E, C = Action.VIEW, Action.EXECUTE, Action.CONFIGURE

# Módulos que se pueden asignar y las acciones que tienen sentido en cada uno.
# Usuarios y Trazabilidad quedan solo para el administrador.
ASSIGNABLE = {
    Module.UPLOADS: (V, E),
    Module.ERRORS: (V, E),
    Module.HISTORY: (V, E),
    Module.REOPENINGS: (V, E),
    Module.INDICATORS: (V,),
    Module.MONITORING: (V, C),
    Module.STRUCTURES: (V, C),
    Module.RULES: (V, C),
}

ROLE_DEFAULTS = {
    Role.PLANT_USER: {
        Module.UPLOADS: {V, E},
        Module.ERRORS: {V, E},
        Module.HISTORY: {V},
        Module.REOPENINGS: {V, E},
        Module.MONITORING: {V},
    },
    Role.PLANT_MANAGER: {Module.INDICATORS: {V}, Module.MONITORING: {V}},
    Role.GENERAL_MANAGER: {Module.INDICATORS: {V}},
}

ALL_PERMISSIONS = {module: set(Action) for module in Module}


def role_defaults(role: str) -> dict[str, set[str]]:
    if role == Role.ADMIN:
        return {module: set(actions) for module, actions in ALL_PERMISSIONS.items()}
    return {module: set(actions) for module, actions in ROLE_DEFAULTS.get(role, {}).items()}


def normalize(permissions: dict[str, set[str]]) -> dict[str, set[str]]:
    """Deja solo acciones válidas y agrega "ver" cuando hay otra acción en el módulo."""
    result = {}
    for module, actions in permissions.items():
        allowed = set(actions) & set(ASSIGNABLE.get(module, ()))
        if allowed:
            result[module] = allowed | {V}
    return result


def describe(permissions: dict[str, set[str]]) -> dict[str, str]:
    """Texto legible de los permisos para la bitácora."""
    labels = {}
    for module in ASSIGNABLE:
        actions = permissions.get(module, set())
        names = [Action(a).label for a in Action if a in actions]
        labels[Module(module).label] = ", ".join(names) or "Sin acceso"
    return labels
