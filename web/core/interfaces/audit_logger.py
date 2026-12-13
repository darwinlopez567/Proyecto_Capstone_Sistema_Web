"""Interfaz de la bitácora de auditoría (RF-09).

Todos los módulos registran sus acciones relevantes a través de esta interfaz.
La bitácora solo admite inserciones: no se edita ni se borra.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class AuditEntry:
    user_id: int | None
    module: str
    action: str
    entity: str
    entity_id: str | None = None
    old_value: str | None = None
    new_value: str | None = None


class AuditLogger(ABC):
    @abstractmethod
    def log(self, entry: AuditEntry) -> None:
        """Registra una acción en la bitácora."""
