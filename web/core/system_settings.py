# Parámetros que el administrador cambia en la pantalla «Cierre y archivos».

from collections.abc import Callable
from dataclasses import dataclass


@dataclass(frozen=True)
class Setting:
    label: str
    default: int
    text: Callable[[int], str]


def _amount(singular: str, plural: str) -> Callable[[int], str]:
    return lambda value: f"{value} {singular if value == 1 else plural}"


SETTINGS = {
    "dias_gracia_entrega": Setting("Días de gracia", 3, _amount("día", "días")),
    "dias_ventana_reapertura": Setting("Días para cargar un periodo reabierto", 3, _amount("día", "días")),
    "conservar_solo_ultimo_excel": Setting(
        "Excel originales",
        1,
        lambda value: "Solo el último de cada usuario" if value else "No borrar nunca",
    ),
    "tamano_max_archivo_mb": Setting("Tamaño máximo del Excel", 50, _amount("MB", "MB")),
}


def describe(values: dict[str, int]) -> dict[str, str]:
    """Texto legible de los valores para la bitácora."""
    return {SETTINGS[key].label: SETTINGS[key].text(value) for key, value in values.items()}
