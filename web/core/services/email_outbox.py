# Deja un correo en la tabla de pendientes a partir de una plantilla.

from django.conf import settings
from django.template.loader import render_to_string

from core.models import OutboxEmail


def queue_email(to: list[str], subject: str, template: str, context: dict | None = None) -> OutboxEmail:
    """Renderiza emails/<template>.txt y .html y guarda el correo como pendiente."""
    data = {"site_name": settings.SITE_NAME, "subject": subject, **(context or {})}
    return OutboxEmail.objects.create(
        to=",".join(to),
        subject=subject,
        body=render_to_string(f"emails/{template}.txt", data),
        html_body=render_to_string(f"emails/{template}.html", data),
    )
