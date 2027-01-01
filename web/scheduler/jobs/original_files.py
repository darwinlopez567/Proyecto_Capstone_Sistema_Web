# Tarea que borra los Excel originales ya reemplazados por otro del mismo usuario (HU-25).

import logging

from django.db import close_old_connections
from django.utils import timezone

from apps.uploads.services.factory import retention_service

logger = logging.getLogger(__name__)


def clean_original_files() -> None:
    close_old_connections()
    removed = retention_service().clean(timezone.now())
    if removed:
        logger.info("Excel originales eliminados: %s", removed)
