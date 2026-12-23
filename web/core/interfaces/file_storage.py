# Interfaz para guardar archivos (originales y de errores).

from abc import ABC, abstractmethod
from dataclasses import dataclass


@dataclass(frozen=True)
class StoredFile:
    file_id: int
    name: str
    content: bytes
    content_type: str


class FileStorage(ABC):
    @abstractmethod
    def save(self, name: str, content: bytes, content_type: str) -> int:
        """Guarda el archivo y devuelve su identificador."""

    @abstractmethod
    def get(self, file_id: int) -> StoredFile:
        """Devuelve el archivo guardado."""

    @abstractmethod
    def delete(self, file_id: int) -> None:
        """Borra el archivo guardado."""
