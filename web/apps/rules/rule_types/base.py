# Descripción de cada tipo de regla para la pantalla de configuración. La lógica
# de validación vive en el servicio ELT (elt/app/domain/rules): cada código de
# aquí corresponde a una clase de allá.

from dataclasses import dataclass, field

# Cómo se eligen las columnas en el formulario.
MANY = "many"  # una o varias columnas
PAIR = "pair"  # columna A y columna B
OPTIONAL = "optional"  # ninguna o varias (vacío = todas las que apliquen)


@dataclass(frozen=True)
class Param:
    name: str
    label: str
    kind: str = "text"  # text, number, choice, list, bool, column
    choices: tuple[tuple[str, str], ...] = ()
    required: bool = False
    help: str = ""


@dataclass(frozen=True)
class RuleType:
    code: str
    label: str
    group: str  # "Una columna" o "Entre columnas"
    help: str
    columns: str = MANY
    params: tuple[Param, ...] = field(default_factory=tuple)
    # False: ya no se ofrece para reglas nuevas (las guardadas siguen funcionando).
    selectable: bool = True

    @property
    def is_cross(self) -> bool:
        return self.group == "Entre columnas"


def text(value) -> str:
    if isinstance(value, list):
        return ", ".join(str(v) for v in value)
    return "" if value is None else str(value)
