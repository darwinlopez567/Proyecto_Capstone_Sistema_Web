# Interfaces de acceso a datos (inversión de dependencias).

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date

from app.domain.models import CategoryConfig, Violation
from app.domain.transform import CleanRecord


@dataclass(frozen=True)
class LoadInfo:
    load_id: int
    plant_id: int
    category_id: int
    file_id: int
    user_id: int
    plant_name: str = ""
    period_start: date | None = None
    period_end: date | None = None


@dataclass(frozen=True)
class LoadResult:
    status: str
    total_rows: int = 0
    valid_rows: int = 0
    rejected_rows: int = 0
    warning_rows: int = 0
    error_file_id: int | None = None
    message: str | None = None
    structure_version_id: int | None = None
    rule_version_id: int | None = None


class LoadRepository(ABC):
    @abstractmethod
    def get(self, load_id: int) -> LoadInfo: ...

    @abstractmethod
    def pending_by_file(self, file_id: int) -> list[LoadInfo]: ...

    @abstractmethod
    def set_status(self, load_id: int, status: str, message: str | None = None) -> None: ...

    @abstractmethod
    def finish(self, load_id: int, result: LoadResult) -> None: ...


class FileRepository(ABC):
    @abstractmethod
    def get(self, file_id: int) -> tuple[str, bytes]: ...

    @abstractmethod
    def save(self, name: str, content: bytes, content_type: str) -> int: ...


class ConfigRepository(ABC):
    @abstractmethod
    def category_config(self, category_id: int) -> CategoryConfig: ...


class RawRepository(ABC):
    @abstractmethod
    def save_rows(self, load_id: int, rows: list[tuple[int, dict]]) -> None: ...

    @abstractmethod
    def mark_valid_rows(self, load_id: int, valid_rows: set[int]) -> None: ...

    @abstractmethod
    def save_violations(self, load_id: int, violations: list[Violation]) -> None: ...


class CleanRepository(ABC):
    @abstractmethod
    def save_records(self, load: LoadInfo, records: list[CleanRecord]) -> None: ...


class AuditRepository(ABC):
    @abstractmethod
    def log(self, user_id: int | None, action: str, entity_id: str, new_value: str) -> None: ...


class UnitOfWork(ABC):
    """Agrupa los repositorios en una sola transacción: todo se guarda o nada."""

    loads: LoadRepository
    files: FileRepository
    config: ConfigRepository
    raw: RawRepository
    clean: CleanRepository
    audit: AuditRepository

    @abstractmethod
    def __enter__(self) -> "UnitOfWork": ...

    @abstractmethod
    def __exit__(self, exc_type, exc, tb) -> None:
        """Confirma si no hubo error; si lo hubo, revierte todo."""
