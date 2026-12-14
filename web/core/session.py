# Tiempos de inactividad de la sesión, configurables en config.parametro.

from core.parameters import get_int_parameter


def session_timeout_seconds() -> int:
    return get_int_parameter("minutos_inactividad_sesion", 15) * 60


def session_warning_seconds() -> int:
    return get_int_parameter("segundos_aviso_inactividad", 60)
