# Operadores de comparación que usan las reglas configurables.

import operator

from app.domain.dates import parse_date
from app.domain.values import clean_text, to_number

OPERATORS = {
    "=": operator.eq,
    "!=": operator.ne,
    ">": operator.gt,
    ">=": operator.ge,
    "<": operator.lt,
    "<=": operator.le,
}

OPERATOR_TEXT = {
    "=": "igual a",
    "!=": "distinto de",
    ">": "mayor que",
    ">=": "mayor o igual que",
    "<": "menor que",
    "<=": "menor o igual que",
}


def convert(value, kind: str):
    """Convierte la celda al tipo de comparación; None si no se puede."""
    if kind == "numero":
        return to_number(value)
    if kind == "fecha":
        return parse_date(value)
    text = clean_text(value)
    return text.casefold() if text else None


def compare(left, op: str, right) -> bool:
    return OPERATORS[op](left, right)


CONDITIONS = ("=", "!=", ">", ">=", "<", "<=", "en_lista", "vacio", "no_vacio")


def meets(value, condition: str, expected=None) -> bool:
    """Evalúa una condición simple sobre una celda (lo usa la regla condicional)."""
    text = clean_text(value)
    if condition == "vacio":
        return not text
    if condition == "no_vacio":
        return bool(text)
    if not text:
        return False
    if condition == "en_lista":
        return text.casefold() in {clean_text(v).casefold() for v in expected or []}
    if condition in ("=", "!="):
        return compare(text.casefold(), condition, clean_text(expected).casefold())
    left, right = to_number(value), to_number(expected)
    return left is not None and right is not None and compare(left, condition, right)


def condition_text(condition: str, expected=None) -> str:
    if condition == "vacio":
        return "vacía"
    if condition == "no_vacio":
        return "con valor"
    if condition == "en_lista":
        return "uno de: " + ", ".join(str(v) for v in expected or [])
    return f"{OPERATOR_TEXT[condition]} {expected}"
