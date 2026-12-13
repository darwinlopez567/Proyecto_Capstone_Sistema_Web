"""Registro de las rutas de los 9 módulos del sistema."""

from django.urls import include, path

# (prefijo de URL, app) — un módulo por requerimiento funcional RF-01..RF-09.
MODULES = [
    ("acceso/", "apps.access"),
    ("usuarios/", "apps.users"),
    ("estructuras/", "apps.structures"),
    ("reglas/", "apps.rules"),
    ("cargas/", "apps.uploads"),
    ("historico/", "apps.history"),
    ("monitoreo/", "apps.monitoring"),
    ("indicadores/", "apps.indicators"),
    ("auditoria/", "apps.audit"),
]


def module_patterns():
    """Devuelve un include() por cada módulo registrado."""
    return [path(prefix, include(f"{app}.urls")) for prefix, app in MODULES]
