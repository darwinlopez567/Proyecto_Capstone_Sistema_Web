# Interfaz de la bitácora de auditoría (RF-09).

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
    # Lo que hace falta para revertir el cambio (ver core.revert) y el registro que se deshace.
    revert: dict | None = None
    reverts_id: int | None = None


class AuditLogger(ABC):
    @abstractmethod
    def log(self, entry: AuditEntry) -> None:
        """Registra una acción en la bitácora."""
