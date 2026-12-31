import json

from django import template

register = template.Library()


@register.filter
def chart_json(chart) -> str:
    """Datos del gráfico para un atributo data-*; Django escapa las comillas."""
    return json.dumps(chart.as_dict(), ensure_ascii=False)
