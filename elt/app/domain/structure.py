# Verificación de la estructura del archivo contra la versión vigente de la categoría.

import difflib
from dataclasses import dataclass, field

from app.domain.models import CategoryConfig
from app.domain.values import clean_text

# Sin estas columnas no se sabe qué filas cargar, aunque la estructura no las marque como obligatorias.
KEY_ROLES = {"FECHA_MUESTREO", "PLANTA"}


@dataclass
class StructureResult:
    """Columnas que faltan (obligatorias y opcionales) y las que no son de la categoría."""

    missing_required: list[str] = field(default_factory=list)
    missing_optional: list[str] = field(default_factory=list)
    unexpected: list[str] = field(default_factory=list)
    suggestions: dict[str, str] = field(default_factory=dict)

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


def check_structure(headers: list[str], config: CategoryConfig) -> StructureResult:
    """Compara los encabezados del archivo con las columnas configuradas."""
    received = [clean_text(h) for h in headers]
    present = {name.casefold() for name in received}
    expected = {c.name.casefold() for c in config.columns}
    result = StructureResult(unexpected=[h for h in received if h and h.casefold() not in expected])
    # Solo se sugieren columnas que no se reconocieron; las demás ya tienen su lugar.
    candidates = {h.casefold(): h for h in result.unexpected}
    for column in config.columns:
        if column.name.casefold() in present:
            continue
        required = column.required or column.role in KEY_ROLES
        (result.missing_required if required else result.missing_optional).append(column.name)
        close = difflib.get_close_matches(column.name.casefold(), candidates, n=1, cutoff=0.8)
        if close:
            result.suggestions[column.name] = candidates.pop(close[0])
    return result


def canonical_headers(headers: list[str], config: CategoryConfig) -> dict[str, str]:
    """Mapa encabezado recibido → nombre configurado (ignora mayúsculas y espacios)."""
    by_fold = {c.name.casefold(): c.name for c in config.columns}
    return {h: by_fold[clean_text(h).casefold()] for h in headers if clean_text(h).casefold() in by_fold}
