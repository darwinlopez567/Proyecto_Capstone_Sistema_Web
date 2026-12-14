# Lectura de los parámetros del sistema guardados en config.parametro.

import logging

from django.db import DatabaseError, connection

logger = logging.getLogger(__name__)


def get_parameter(key: str, default: str) -> str:
    """Devuelve el valor del parámetro o el valor por defecto si no existe."""
    try:
        with connection.cursor() as cursor:
            cursor.execute("SELECT valor FROM config.parametro WHERE clave = %s", [key])
            row = cursor.fetchone()
    except DatabaseError:
        logger.warning("No se pudo leer el parámetro %s; se usa %s", key, default)
        return default
    return row[0] if row and row[0] not in (None, "") else default


def get_int_parameter(key: str, default: int) -> int:
    try:
        return int(get_parameter(key, str(default)))
    except ValueError:
        return default
