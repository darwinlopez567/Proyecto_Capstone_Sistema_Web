# Menú lateral: cada opción pertenece a un módulo y aparece si el usuario tiene
# permiso de ver ese módulo y si el módulo ya registró su ruta.

from dataclasses import dataclass

from django.urls import NoReverseMatch, reverse

from core.module_permissions import Action
from core.modules import Module


@dataclass(frozen=True)
class MenuItem:
    label: str
    url_name: str
    icon: str
    module: str | None = None
    action: str = Action.VIEW
    inside: str | None = None


MENU = [
    ("General", [MenuItem("Inicio", "home", "home")]),
    (
        "Operación",
        [
            MenuItem("Monitoreo y alertas", "monitoring:index", "activity", Module.MONITORING),
            MenuItem("Carga y ejecución ELT", "uploads:index", "upload", Module.UPLOADS),
            MenuItem("Archivos con errores", "uploads:errors", "alert", Module.ERRORS),
            MenuItem("Histórico y reproceso", "history:index", "history", Module.HISTORY),
            # Es una pestaña de Monitoreo: solo sale aquí para quien no puede ver ese módulo.
            MenuItem(
                "Reapertura de periodos",
                "monitoring:reopenings",
                "unlock",
                Module.REOPENINGS,
                inside=Module.MONITORING,
            ),
        ],
    ),
    ("Análisis", [MenuItem("Indicadores", "indicators:index", "chart", Module.INDICATORS)]),
    (
        "Configuración",
        [
            MenuItem("Estructuras", "structures:index", "columns", Module.STRUCTURES),
            MenuItem("Reglas de validación", "rules:index", "check", Module.RULES),
            MenuItem(
                "Calendario de entregas",
                "monitoring:schedules",
                "calendar",
                Module.MONITORING,
                Action.CONFIGURE,
            ),
            MenuItem("Cierre y archivos", "monitoring:settings", "lock", Module.MONITORING, Action.CONFIGURE),
            MenuItem(
                "Datos para indicadores",
                "indicators:settings",
                "chart",
                Module.INDICATORS,
                Action.CONFIGURE,
            ),
            MenuItem("Usuarios y permisos", "users:index", "users", Module.USERS),
            MenuItem("Trazabilidad", "audit:index", "shield", Module.AUDIT),
        ],
    ),
]


def _entry(item: MenuItem, user, current_path: str) -> dict | None:
    if item.module and not user.has_module_permission(item.module, item.action):
        return None
    if item.inside and user.has_module_permission(item.inside):
        return None
    try:
        url = reverse(item.url_name)
    except NoReverseMatch:
        return None
    active = current_path == url if url == "/" else current_path.startswith(url)
    return {"label": item.label, "url": url, "icon": item.icon, "active": active}


def build_menu(user, current_path: str) -> list[dict]:
    """Devuelve las secciones con las opciones visibles para el usuario."""
    sections = []
    for title, items in MENU:
        entries = [entry for item in items if (entry := _entry(item, user, current_path))]
        if entries:
            sections.append({"title": title, "items": entries})
    _keep_most_specific(sections)
    return sections


def _keep_most_specific(sections: list[dict]) -> None:
    # Si dos opciones coinciden con la ruta (/estructuras/ y /estructuras/catalogos/), queda la más larga.
    active = [entry for section in sections for entry in section["items"] if entry["active"]]
    longest = max(active, key=lambda entry: len(entry["url"]), default=None)
    for entry in active:
        entry["active"] = entry is longest
