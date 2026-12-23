# Correo con los archivos de errores que el usuario no descargó a tiempo (HU-20).

import json
from collections.abc import Callable
from datetime import datetime, timedelta
from itertools import groupby

from django.contrib.auth import get_user_model

from apps.uploads.models import Load
from apps.uploads.repositories import ErrorFileRepository
from core.interfaces import AuditEntry
from core.modules import Module

from .error_files import ErrorFile, ErrorFileService


class ErrorEmailService:
    def __init__(self, files: ErrorFileRepository, describer: ErrorFileService, queue_email: Callable):
        self.files = files
        self.describer = describer
        self.queue_email = queue_email

    def queue_overdue(self, now: datetime, hours: int) -> int:
        """Encola un correo por cada Excel cargado hace más de esas horas; devuelve cuántos."""
        limit = now - timedelta(hours=hours)
        loads = self.files.awaiting_email()
        users = get_user_model().objects.filter(is_active=True).in_bulk({load.user_id for load in loads})
        queued = 0
        for _, group in groupby(loads, key=lambda load: load.original_file_id):
            items = list(group)
            user = users.get(items[0].user_id)
            # Las plantas de un mismo Excel van juntas: se espera a que venza la última.
            if user and all(load.processed_at <= limit for load in items):
                self._queue(user, items, hours)
                queued += 1
        return queued

    def _queue(self, user, loads: list[Load], hours: int) -> None:
        files = self.describer.describe(loads)
        self.queue_email(
            to=[user.email],
            subject=f"Archivo de errores de su carga de {files[0].category}",
            template="error_files",
            context={"user": user, "files": files, "original_name": files[0].original_name, "hours": hours},
            attachments=[(file.load.error_file_id, file.name) for file in files],
            audit=self._audit_entry(user, files),
        )

    def _audit_entry(self, user, files: list[ErrorFile]) -> AuditEntry:
        details = {
            "Destinatario": user.email,
            "Archivo": files[0].original_name,
            "Plantas": ", ".join(dict.fromkeys(file.plant for file in files)),
            "Categoría": files[0].category,
            "Periodo": ", ".join(dict.fromkeys(file.load.period_text for file in files)),
        }
        return AuditEntry(
            None,
            Module.ERRORS,
            "enviar_errores",
            "carga",
            ", ".join(str(file.load.pk) for file in files)[:50],
            new_value=json.dumps(details, ensure_ascii=False),
        )
