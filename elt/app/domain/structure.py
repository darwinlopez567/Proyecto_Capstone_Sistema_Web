# Verificación de la estructura del archivo contra la versión vigente de la categoría.

import difflib
import re
import unicodedata
from dataclasses import dataclass, field

from app.domain.models import CategoryConfig
from app.domain.values import clean_text

# Sin estas columnas no se sabe qué filas cargar, aunque la estructura no las marque como obligatorias.
KEY_ROLES = {"FECHA_MUESTREO", "PLANTA"}

# Signos que no cambian el nombre de una columna: «Grasa_C_NC», «grasa c/nc» y «GRASA C/NC» son la misma.
SEPARATORS = re.compile(r"[\s_()\[\]{}.,;:/\\\-]+")


def header_key(text) -> str:
    """Nombre sin mayúsculas, tildes, paréntesis, guiones bajos ni signos de puntuación."""
    plain = unicodedata.normalize("NFKD", clean_text(text)).encode("ascii", "ignore").decode()
    return SEPARATORS.sub(" ", plain.casefold()).strip()


@dataclass
class StructureResult:
    """Columnas que faltan (obligatorias y opcionales) y las que no son de la categoría."""

    missing_required: list[str] = field(default_factory=list)
    missing_optional: list[str] = field(default_factory=list)
    unexpected: list[str] = field(default_factory=list)
    # Columna de la estructura → encabezado del Excel que se le parece.
    suggestions: dict[str, str] = field(default_factory=dict)
    # Encabezado del Excel → columna de la estructura, para todo lo reconocido.
    matched: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.missing_required

    def summary(self) -> str:
        if self.ok:
            return "La estructura coincide"
        parts = []
        for column in self.missing_required:
            hint = self.suggestions.get(column)
            parts.append(f"'{column}'" + (f" (¿quiso decir '{hint}'?)" if hint else ""))
        return "Faltan columnas obligatorias: " + ", ".join(parts)


def _unique(names) -> dict[str, str]:
    """Clave → nombre, solo para las claves que no se repiten."""
    seen: dict[str, list[str]] = {}
    for name in names:
        seen.setdefault(header_key(name), []).append(name)
    return {key: items[0] for key, items in seen.items() if key and len(items) == 1}


def _typo(first: str, second: str) -> bool:
    """Una sola palabra mal escrita; «mayor» y «menor» o «37» y «55» son columnas distintas."""
    words, others = first.split(), second.split()
    if len(words) != len(others):
        return False
    changed = [(a, b) for a, b in zip(words, others, strict=True) if a != b]
    if len(changed) != 1:
        return False
    word, other = changed[0]
    if any(char.isdigit() for char in word + other):
        return False
    return difflib.SequenceMatcher(None, word, other).ratio() >= 0.75


def _similar(column: str, candidates: dict[str, str]) -> str | None:
    """Encabezado parecido: una palabra mal escrita, o el mismo nombre con la unidad agregada o quitada."""
    key = header_key(column)
    options = [k for k in candidates if _typo(key, k) or k.startswith(key + " ") or key.startswith(k + " ")]
    return options[0] if len(options) == 1 else None


def check_structure(headers: list[str], config: CategoryConfig) -> StructureResult:
    """Compara los encabezados del archivo con las columnas configuradas.

    Se asocian solos los nombres iguales sin contar mayúsculas, tildes, paréntesis ni puntuación:
    «GRASA», «grasa» y «Grasa» son la misma columna. Los que solo se parecen se avisan, no se asocian.
    """
    received = [h for h in (clean_text(h) for h in headers) if h]
    columns = [c.name for c in config.columns]
    result = StructureResult()

    by_fold = {name.casefold(): name for name in columns}
    for header in received:
        if header.casefold() in by_fold:
            result.matched[header] = by_fold[header.casefold()]

    free_columns = _unique(c for c in columns if c not in result.matched.values())
    free_headers = _unique(h for h in received if h not in result.matched)
    for key, header in free_headers.items():
        if key in free_columns:
            result.matched[header] = free_columns.pop(key)

    result.unexpected = [h for h in received if h not in result.matched]
    # Solo se sugieren encabezados que no se reconocieron, y cada uno para una sola columna.
    candidates = {header_key(h): h for h in result.unexpected}
    for column in config.columns:
        if column.name in result.matched.values():
            continue
        required = column.required or column.role in KEY_ROLES
        (result.missing_required if required else result.missing_optional).append(column.name)
        close = _similar(column.name, candidates)
        if close:
            result.suggestions[column.name] = candidates.pop(close)
    return result


def canonical_headers(headers: list[str], config: CategoryConfig) -> dict[str, str]:
    """Mapa encabezado recibido → nombre configurado."""
    matched = check_structure(headers, config).matched
    return {h: matched[clean_text(h)] for h in headers if clean_text(h) in matched}
