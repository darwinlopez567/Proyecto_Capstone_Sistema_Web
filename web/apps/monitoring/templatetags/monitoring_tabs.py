from django import template
from django.urls import reverse

from core.modules import Module

register = template.Library()

TABS = [
    ("Monitoreo", "monitoring:index", Module.MONITORING),
    ("Reapertura de periodos", "monitoring:reopenings", Module.REOPENINGS),
]


@register.inclusion_tag("monitoring/_tabs.html")
def monitoring_tabs(user, current: str):
    """Pestañas del módulo de monitoreo que el usuario puede ver."""
    tabs = [
        {"label": label, "url": reverse(name), "active": name == f"monitoring:{current}"}
        for label, name, module in TABS
        if user.has_module_permission(module)
    ]
    return {"tabs": tabs if len(tabs) > 1 else []}
