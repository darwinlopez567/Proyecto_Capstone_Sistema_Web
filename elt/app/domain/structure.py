"""Verificación de la estructura del archivo contra la versión vigente de la categoría.

Si faltan columnas, el archivo no se procesa (estado NO_EJECUTADA).
"""

import difflib
from dataclasses import dataclass, field

from app.domain.models import CategoryConfig
from app.domain.values import clean_text


@dataclass
class StructureResult:
    missing: list[str] = field(default_factory=list)
    unexpected: list[str] = field(default_factory=list)
    suggestions: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.missing

    def summary(self) -> str:
        if self.ok:
            return "La estructura coincide"
        parts = []
        for column in self.missing:
            hint = self.suggestions.get(column)
            parts.append(f"'{column}'" + (f" (¿quiso decir '{hint}'?)" if hint else ""))
        return "Faltan columnas: " + ", ".join(parts)


def check_structure(headers: list[str], config: CategoryConfig) -> StructureResult:
    """Compara los encabezados del archivo con las columnas configuradas."""
    received = [clean_text(h) for h in headers]
    expected = [c.name for c in config.columns]
    lookup = {name.casefold(): name for name in received}
    result = StructureResult()
    for column in expected:
        if column.casefold() not in lookup:
            result.missing.append(column)
            close = difflib.get_close_matches(column, received, n=1, cutoff=0.75)
            if close:
                result.suggestions[column] = close[0]
    expected_folded = {c.casefold() for c in expected}
    result.unexpected = [h for h in received if h and h.casefold() not in expected_folded]
    return result


def canonical_headers(headers: list[str], config: CategoryConfig) -> dict[str, str]:
    """Mapa encabezado recibido → nombre configurado (ignora mayúsculas y espacios)."""
    by_fold = {c.name.casefold(): c.name for c in config.columns}
    return {h: by_fold[clean_text(h).casefold()] for h in headers if clean_text(h).casefold() in by_fold}
