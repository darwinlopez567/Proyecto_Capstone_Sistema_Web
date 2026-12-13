"""Roles del sistema y verificación de acceso por planta en el servidor (RNF-01)."""

from enum import StrEnum


class Role(StrEnum):
    ADMIN = "administrador"
    PLANT_USER = "usuario_planta"
    PLANT_MANAGER = "gerente_planta"
    GENERAL_MANAGER = "gerente_general"


# Roles que pueden ver datos de todas las plantas.
ALL_PLANTS_ROLES = {Role.ADMIN, Role.GENERAL_MANAGER}


def can_access_plant(role: Role, user_plant_ids: set[int], plant_id: int) -> bool:
    """Indica si un rol puede ver o cargar datos de la planta indicada."""
    if role in ALL_PLANTS_ROLES:
        return True
    return plant_id in user_plant_ids
