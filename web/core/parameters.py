# Lectura de los parámetros del sistema guardados en config.parametro.

import logging

from django.core.cache import cache
from django.db import DatabaseError, connection

logger = logging.getLogger(__name__)

CACHE_SECONDS = 60


def _read(key: str) -> str | None:
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT valor FROM config.parametro WHERE clave = %s", [key])
            row = cursor.fetchone()
    except DatabaseError:
        logger.warning("No se pudo leer el parámetro %s", key)
        return None
    return row[0] if row and row[0] not in (None, "") else None


def get_parameter(key: str, default: str) -> str:
    """Devuelve el valor del parámetro (guardado un minuto en caché) o el valor por defecto."""
    value = cache.get(f"parametro:{key}")
    if value is None:
        value = _read(key) or default
        cache.set(f"parametro:{key}", value, CACHE_SECONDS)
    return value


def get_int_parameter(key: str, default: int) -> int:
    try:
        return int(get_parameter(key, str(default)))
    except ValueError:
        return default
