# Revisa que una regla tenga lo que su tipo necesita, igual que lo revisa el
# servicio ELT antes de usarla.

import re

from .base import MANY, PAIR
from .catalog import get_type


def _number(value):
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def _check_params(code: str, params: dict) -> list[str]:
    errors = []
    if code == "rango":
        low, high = _number(params.get("minimo")), _number(params.get("maximo"))
        if low is None and high is None:
            errors.append("Indique un mínimo, un máximo o ambos.")
        elif low is not None and high is not None and low > high:
            errors.append("El mínimo no puede ser mayor que el máximo.")
    if code == "formato" and params.get("formato") == "patron":
        try:
            re.compile(params.get("patron") or "")
        except re.error:
            errors.append("El patrón no es una expresión regular válida.")
        if not params.get("patron"):
            errors.append("Escriba el patrón.")
    if code == "condicional":
        for key, value_key in (("si_condicion", "si_valor"), ("entonces_condicion", "entonces_valor")):
            if params.get(key) not in (None, "vacio", "no_vacio") and params.get(value_key) in (None, "", []):
                errors.append("Escriba el valor con el que se compara cada columna.")
                break
    return errors


def validate_rule(
    code: str, columns: list[str], params: dict, available: list[str], catalogs: dict | None = None
) -> list[str]:
    rule_type = get_type(code)
    if rule_type is None:
        return [f"Tipo de regla desconocido: {code}"]
    errors = []
    if rule_type.columns == MANY and not columns:
        errors.append("Elija al menos una columna.")
    if rule_type.columns == PAIR and (len(columns) != 2 or columns[0] == columns[1]):
        errors.append("Elija dos columnas distintas.")
    missing = [c for c in columns if c not in available]
    if missing:
        errors.append(f"Estas columnas no están en la estructura vigente: {', '.join(missing)}.")
    for param in rule_type.params:
        if param.required and params.get(param.name) in (None, "", []):
            errors.append(f"Complete «{param.label}».")
    if code == "lista_permitida" and not params.get("valores"):
        manual = [c for c in columns if c not in (catalogs or {})]
        if manual:
            errors.append(f"Escriba los valores permitidos de: {', '.join(manual)}.")
    return errors + _check_params(code, params)
