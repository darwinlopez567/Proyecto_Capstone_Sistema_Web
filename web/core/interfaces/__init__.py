"""Interfaces (inversión de dependencias): los servicios dependen de ellas, no de la implementación."""

from .audit_logger import AuditEntry, AuditLogger
from .email_sender import EmailMessage, EmailSender
from .file_storage import FileStorage, StoredFile

__all__ = [
    "AuditEntry",
    "AuditLogger",
    "EmailMessage",
    "EmailSender",
    "FileStorage",
    "StoredFile",
]
