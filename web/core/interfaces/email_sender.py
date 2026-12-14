# Interfaz para enviar correos (implementaciones: SMTP y de prueba).

from abc import ABC, abstractmethod
from dataclasses import dataclass, field


@dataclass(frozen=True)
class EmailMessage:
    to: list[str]
    subject: str
    body: str
    html_body: str | None = None
    attachments: list[tuple[str, bytes]] = field(default_factory=list)


class EmailSender(ABC):
    @abstractmethod
    def send(self, message: EmailMessage) -> None:
        """Envía el correo o lanza una excepción si falla."""
