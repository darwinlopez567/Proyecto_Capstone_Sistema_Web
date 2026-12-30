from django import template
from django.urls import reverse

from core.modules import Module
from core.permissions import Role

register = template.Library()


@register.inclusion_tag("monitoring/_tabs.html")
def monitoring_tabs(user, current: str):
    """Pestañas del módulo: la planta pide la reapertura y el administrador revisa las solicitudes."""
    tabs = []
    if user.has_module_permission(Module.MONITORING):
        tabs.append(("Monitoreo", "index"))
    if user.role == Role.ADMIN:
        tabs.append(("Solicitudes de reapertura", "reopening_inbox"))
    elif user.has_module_permission(Module.REOPENINGS):
        tabs.append(("Pedir reapertura", "reopenings"))
    if len(tabs) < 2:
        return {"tabs": []}
    return {
        "tabs": [
            {"label": label, "url": reverse(f"monitoring:{name}"), "active": name == current}
            for label, name in tabs
        ]
    }
