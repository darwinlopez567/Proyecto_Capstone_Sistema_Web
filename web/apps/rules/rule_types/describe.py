# Texto corto de la condición de una regla, para las tablas y la bitácora.

from .base import text
from .catalog import CONDITIONS, DATA_TYPES, FORMATS, OPERATORS

_DATA_TYPES = dict(DATA_TYPES)
_FORMATS = dict(FORMATS)
_OPERATORS = dict(OPERATORS)
_CONDITIONS = dict(CONDITIONS)


def _range(p: dict) -> str:
    low, high = p.get("minimo"), p.get("maximo")
    if low is not None and high is not None:
        return f"Entre {low} y {high}"
    return f"Mínimo {low}" if low is not None else f"Máximo {high}"


def _condition(column: str, condition: str, value) -> str:
    label = _CONDITIONS.get(condition, condition).replace(" (separados por coma)", "")
    if condition in ("vacio", "no_vacio"):
        return f"«{column}» {label}"
    return f"«{column}» es {label} {text(value)}"


def _conditional(columns: list, p: dict) -> str:
    first, second = (columns + ["?", "?"])[:2]
    when = _condition(first, p.get("si_condicion"), p.get("si_valor"))
    then = _condition(second, p.get("entonces_condicion"), p.get("entonces_valor"))
    return f"Si {when}, {then}"


DESCRIBERS = {
    "obligatorio": lambda c, p: "No puede estar vacía",
    "tipo_dato": lambda c, p: f"Debe ser {_DATA_TYPES.get(p.get('tipo'), p.get('tipo')).lower()}",
    "rango": lambda c, p: _range(p),
    "formato": lambda c, p: (
        f"Patrón {p.get('patron')}" if p.get("formato") == "patron" else _FORMATS.get(p.get("formato"), "")
    ),
    "lista_permitida": lambda c, p: (
        f"Uno de: {text(p.get('valores'))}" if p.get("valores") else "Según el catálogo"
    ),
    "valor_cumplimiento": lambda c, p: "C, NC o N/A",
    "sin_caracteres_raros": lambda c, p: "Sin espacios de más ni caracteres ocultos",
    "sin_duplicados": lambda c, p: "Sin filas repetidas en " + " + ".join(c),
    "condicional": _conditional,
    "comparacion": lambda c, p: (
        f"«{(c + ['?'])[0]}» {_OPERATORS.get(p.get('operador'), '')} «{(c + ['?', '?'])[1]}»"
    ),
    "cumplimiento_completo": lambda c, p: "Con resultado C o NC; sin resultado N/A o vacío",
    "coherencia_dictamen": lambda c, p: "El dictamen final coincide con los C/NC de la fila",
}


def describe_condition(rule_type: str, columns: list, params: dict) -> str:
    describer = DESCRIBERS.get(rule_type)
    return describer(list(columns), params or {}) if describer else rule_type
