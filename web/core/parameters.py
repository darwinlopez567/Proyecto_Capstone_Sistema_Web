# Lectura y escritura de los parámetros del sistema guardados en config.parametro.

import logging

from django.core.cache import cache
from django.db import DatabaseError

from core.models import Parameter

logger = logging.getLogger(__name__)

CACHE_SECONDS = 60


def _read(key: str) -> str | None:
    try:
        value = Parameter.objects.filter(pk=key).values_list("value", flat=True).first()
    except DatabaseError:
        logger.warning("No se pudo leer el parámetro %s", key)
        return None
    return value or None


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


def save_parameters(values: dict[str, int]) -> None:
    """Guarda los valores; los demás procesos los ven al vencer su caché, en un minuto como máximo."""
    for key, value in values.items():
        Parameter.objects.update_or_create(pk=key, defaults={"value": str(value)})
    cache.delete_many([f"parametro:{key}" for key in values])
