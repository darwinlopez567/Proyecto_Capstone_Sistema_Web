# Parámetros que el administrador cambia en las pantallas de configuración.

from collections.abc import Callable
from dataclasses import dataclass

from core.modules import Module
from core.parameters import get_int_parameter


@dataclass(frozen=True)
class Setting:
    label: str
    default: int
    text: Callable[[int], str]


def _amount(singular: str, plural: str) -> Callable[[int], str]:
    return lambda value: f"{value} {singular if value == 1 else plural}"


CLOSING_SETTINGS = {
    "dias_gracia_entrega": Setting("Días de gracia", 3, _amount("día", "días")),
    "dias_ventana_reapertura": Setting("Días para cargar un periodo reabierto", 3, _amount("día", "días")),
    "conservar_solo_ultimo_excel": Setting(
        "Excel originales",
        1,
        lambda value: "Solo el último de cada usuario" if value else "No borrar nunca",
    ),
    "tamano_max_archivo_mb": Setting("Tamaño máximo del Excel", 50, _amount("MB", "MB")),
}


# Cómo se trabajaba antes del sistema, para comparar en los indicadores de impacto.
BASELINE_SETTINGS = {
    "antes_datos_correctos": Setting("Datos correctos", 20, _amount("%", "%")),
    "antes_registros_rechazados": Setting("Registros rechazados", 80, _amount("%", "%")),
    "antes_dias_espera": Setting("Días de espera de la información", 5, _amount("día", "días")),
    "antes_dias_actualizar": Setting("Días para actualizar los indicadores", 7, _amount("día", "días")),
    "antes_horas_demora": Setting("Demora de la consolidación", 6, _amount("hora", "horas")),
}


@dataclass(frozen=True)
class SettingGroup:
    """Parámetros que se guardan juntos en una pantalla."""

    key: str
    title: str
    module: str
    action: str
    settings: dict[str, Setting]

    def current(self) -> dict[str, int]:
        return {key: get_int_parameter(key, setting.default) for key, setting in self.settings.items()}

    def describe(self, values: dict[str, int]) -> dict[str, str]:
        """Texto legible de los valores para la bitácora."""
        return {self.settings[key].label: self.settings[key].text(value) for key, value in values.items()}


CLOSING = SettingGroup(
    "cierre", "Cierre y archivos", Module.MONITORING, "configurar_cierre", CLOSING_SETTINGS
)
BASELINE = SettingGroup(
    "antes", "Datos de antes del sistema", Module.INDICATORS, "configurar_antes", BASELINE_SETTINGS
)
GROUPS = {group.key: group for group in (CLOSING, BASELINE)}
