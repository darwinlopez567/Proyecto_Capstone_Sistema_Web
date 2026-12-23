# Deja un correo en la tabla de pendientes a partir de una plantilla.

import json
from dataclasses import asdict

from django.conf import settings
from django.db import transaction
from django.template.loader import render_to_string

from core.interfaces import AuditEntry
from core.models import OutboxAttachment, OutboxEmail


@transaction.atomic
def queue_email(
    to: list[str],
    subject: str,
    template: str,
    context: dict | None = None,
    attachments: list[tuple[int, str]] | None = None,
    audit: AuditEntry | None = None,
) -> OutboxEmail:
    """Renderiza emails/<template>.txt y .html y guarda el correo como pendiente.

    Los adjuntos son archivos ya guardados (id y nombre); audit se registra cuando el correo sale."""
    data = {"site_name": settings.SITE_NAME, "subject": subject, **(context or {})}
    email = OutboxEmail.objects.create(
        to=",".join(to),
        subject=subject,
        body=render_to_string(f"emails/{template}.txt", data),
        html_body=render_to_string(f"emails/{template}.html", data),
        audit=json.dumps(asdict(audit), ensure_ascii=False) if audit else "",
    )
    for file_id, name in attachments or []:
        OutboxAttachment.objects.create(email=email, file_id=file_id, name=name)
    return email
