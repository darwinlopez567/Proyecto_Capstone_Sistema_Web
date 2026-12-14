# Menú lateral: cada opción indica qué roles la ven. Una opción aparece
# cuando su módulo ya tiene la ruta registrada.

from dataclasses import dataclass

from django.urls import NoReverseMatch, reverse

from core.permissions import Role

ALL_ROLES = frozenset(Role)
ADMIN = frozenset({Role.ADMIN})
PLANT_ROLES = frozenset({Role.ADMIN, Role.PLANT_USER, Role.PLANT_MANAGER})
UPLOAD_ROLES = frozenset({Role.ADMIN, Role.PLANT_USER})
INDICATOR_ROLES = frozenset({Role.ADMIN, Role.PLANT_MANAGER, Role.GENERAL_MANAGER})


@dataclass(frozen=True)
class MenuItem:
    label: str
    url_name: str
    icon: str
    roles: frozenset


MENU = [
    ("General", [MenuItem("Inicio", "home", "home", ALL_ROLES)]),
    (
        "Operación",
        [
            MenuItem("Monitoreo y alertas", "monitoring:index", "activity", PLANT_ROLES),
            MenuItem("Carga y ejecución ELT", "uploads:index", "upload", UPLOAD_ROLES),
            MenuItem("Archivos con errores", "uploads:errors", "alert", UPLOAD_ROLES),
            MenuItem("Histórico y reproceso", "history:index", "history", ADMIN),
            MenuItem("Reapertura de periodos", "history:reopenings", "unlock", ADMIN),
        ],
    ),
    (
        "Análisis",
        [
            MenuItem("Indicadores", "indicators:index", "chart", INDICATOR_ROLES),
        ],
    ),
    (
        "Configuración",
        [
            MenuItem("Estructuras", "structures:index", "columns", ADMIN),
            MenuItem("Reglas de validación", "rules:index", "check", ADMIN),
            MenuItem("Usuarios y permisos", "users:index", "users", ADMIN),
            MenuItem("Trazabilidad", "audit:index", "shield", ADMIN),
        ],
    ),
]


def build_menu(role: str, current_path: str) -> list[dict]:
    """Devuelve las secciones con las opciones visibles para el rol."""
    sections = []
    for title, items in MENU:
        entries = []
        for item in items:
            if role not in item.roles:
                continue
            try:
                url = reverse(item.url_name)
            except NoReverseMatch:
                continue
            active = current_path == url if url == "/" else current_path.startswith(url)
            entries.append({"label": item.label, "url": url, "icon": item.icon, "active": active})
        if entries:
            sections.append({"title": title, "items": entries})
    return sections
