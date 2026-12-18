# Nombres de las vistas y columnas para el tablero de Power BI. Siguen el estilo
# del modelo de julio: palabras unidas con guion bajo (ej. Danofloxacina_C_NC).

import re
import unicodedata

MAX_LENGTH = 128
# Vistas fijas del modelo de julio que crean los scripts de database/.
RESERVED_VIEWS = {
    "dim_negocio",
    "dim_planta",
    "dim_linea",
    "dim_clase_muestra",
    "dim_tipogranja",
    "dim_fecha",
    "logs_ejecucion_etl",
}


def _join(text: str) -> str:
    return "_".join(part for part in re.split(r"[^\w#]+", text.replace("°", "")) if part)


def default_column_name(excel_name: str) -> str:
    """Propuesta a partir del nombre del Excel: «Tilosina C/NC» → «Tilosina_C_NC»."""
    return _join(excel_name)[:MAX_LENGTH]


def default_view_name(category_name: str) -> str:
    """Propuesta sin tildes a partir de la categoría: «Antibióticos» → «Antibioticos»."""
    plain = unicodedata.normalize("NFKD", category_name).encode("ascii", "ignore").decode()
    return _join(plain)[:MAX_LENGTH]


def name_problem(name: str) -> str | None:
    """Motivo por el que un nombre no sirve para SQL Server, o None si sirve."""
    if not name:
        return "Escriba el nombre."
    if name != name.strip():
        return "No puede tener espacios al inicio ni al final."
    if len(name) > MAX_LENGTH:
        return f"No puede superar los {MAX_LENGTH} caracteres."
    if "]" in name or any(ord(char) < 32 for char in name):
        return "No puede tener el carácter ] ni caracteres de control."
    return None
