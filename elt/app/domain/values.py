# Normalización de valores tal como vienen en los Excel de las plantas.

import math

COMPLIANT = {"C", "CUMPLE", "SI CUMPLE", "SÍ CUMPLE"}
NOT_COMPLIANT = {"NC", "NO CUMPLE", "N/C"}
NOT_APPLICABLE = {"", "NA", "N/A", "NO APLICA", "-"}

# Espacios invisibles que suelen venir al copiar y pegar.
INVISIBLE = {" ": " ", "​": "", "﻿": ""}


# Textos que en los Excel de las plantas significan "sin dato".
NO_DATA = {"N/A", "NA", "NULL", "NAN", "NONE"}


def without_no_data(data):
    """Copia de la tabla con las celdas "N/A" y similares vacías, para validarlas como sin dato."""
    return data.map(lambda value: None if isinstance(value, str) and value.upper() in NO_DATA else value)


def clean_text(value) -> str:
    """Convierte el valor a texto sin espacios invisibles ni espacios extremos."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return ""
    text = str(value)
    for char, replacement in INVISIBLE.items():
        text = text.replace(char, replacement)
    return " ".join(text.split())


def is_blank(value) -> bool:
    if value is not None and not isinstance(value, (str, float)):
        return False  # números enteros y fechas
    return clean_text(value) == ""


def normalize_compliance(value) -> str | None:
    """Devuelve 'C', 'NC' o 'NA'; None si el valor no se reconoce."""
    text = clean_text(value).upper()
    if text in COMPLIANT:
        return "C"
    if text in NOT_COMPLIANT:
        return "NC"
    if text in NOT_APPLICABLE:
        return "NA"
    return None


COMPLIANCE_VALUE = {"C": 1, "NC": 0, "NA": None}


def to_number(value) -> float | None:
    """Convierte '1,5' o ' 2.3 ' a número; None si no es numérico."""
    text = clean_text(value).replace(",", ".")
    try:
        return float(text)
    except ValueError:
        return None
