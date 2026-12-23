# Tarea que prepara el correo de los archivos de errores sin descargar (HU-20).

import logging

from django.db import close_old_connections
from django.utils import timezone

from apps.uploads.services.factory import error_email_service
from core.parameters import get_int_parameter

logger = logging.getLogger(__name__)


def queue_error_files() -> None:
    close_old_connections()
    queued = error_email_service().queue_overdue(timezone.now(), get_int_parameter("horas_envio_errores", 24))
    if queued:
        logger.info("Correos de errores en cola: %s", queued)
