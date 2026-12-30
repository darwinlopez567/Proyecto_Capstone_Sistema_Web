# Interfaces de acceso a datos (inversión de dependencias).

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date

from app.domain.comparison import LoadComparison, ProblemKey, RowChange
from app.domain.models import CategoryConfig, Violation
from app.domain.transform import CleanData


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
class RawRow:
    """Fila del Excel tal como llegó, con su fecha de muestreo y si pasó la validación."""

    number: int
    data: dict
    sample_date: date | None
    is_valid: bool


@dataclass(frozen=True)
class StoredRow:
    """Fila guardada en crudo, con el resultado de su última validación."""

    number: int
    data: dict
    is_valid: bool
    is_current: bool


@dataclass(frozen=True)
class StoredLoad:
    """Carga vigente que se puede reprocesar y la estructura con la que se guardó."""

    load: LoadInfo
    structure_version_id: int
    file_name: str


@dataclass(frozen=True)
class ReprocessInfo:
    reprocess_id: int
    category_id: int
    rule_version_id: int
    user_id: int


@dataclass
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
    is_current: bool = False
    period_start: date | None = None
    period_end: date | None = None
    replaced_load_id: int | None = None


class LoadRepository(ABC):
    @abstractmethod
    def pending_by_file(self, file_id: int) -> list[LoadInfo]: ...

    @abstractmethod
    def claim(self, file_id: int) -> list[LoadInfo]:
        """Pasa a PROCESANDO las cargas pendientes o fallidas del archivo y las devuelve."""

    @abstractmethod
    def set_progress(self, load_ids: list[int], percent: int, message: str) -> None: ...

    @abstractmethod
    def fail_processing(self, message: str) -> None:
        """Marca como fallidas las cargas que quedaron en proceso."""

    @abstractmethod
    def wait_turn(self) -> None:
        """Deja guardar una sola carga a la vez: dos podrían quedar vigentes en las mismas fechas."""

    @abstractmethod
    def replace_previous(self, load: LoadInfo, start: date, end: date) -> int | None:
        """Retira los datos vigentes de la planta y categoría en esas fechas.

        Una carga que conserva datos de otras fechas sigue vigente. Devuelve la última afectada.
        """

    @abstractmethod
    def finish(self, load_id: int, result: LoadResult) -> None: ...

    @abstractmethod
    def update_outcome(self, load_id: int, rule_version_id: int, error_file_id: int | None) -> None:
        """Vuelve a contar las filas de una carga reprocesada y guarda su nuevo archivo de errores."""

    @abstractmethod
    def set_rule_version(self, load_ids: list[int], rule_version_id: int) -> None: ...


class FileRepository(ABC):
    @abstractmethod
    def get(self, file_id: int) -> tuple[str, bytes]: ...

    @abstractmethod
    def save(self, name: str, content: bytes, content_type: str) -> int: ...


class ConfigRepository(ABC):
    @abstractmethod
    def category_config(self, category_id: int) -> CategoryConfig:
        """Configuración vigente, con la que se ejecutan las cargas."""

    @abstractmethod
    def reprocess_config(
        self, category_id: int, structure_version_id: int, rule_version_id: int
    ) -> CategoryConfig:
        """Configuración con versiones elegidas. Reconoce también los catálogos ya desactivados."""

    @abstractmethod
    def rule_types(self, category_id: int) -> dict[int, str]:
        """Tipo de cada regla de la categoría, de todas sus versiones."""


class RawRepository(ABC):
    @abstractmethod
    def save_rows(self, load_id: int, rows: list[RawRow]) -> None: ...

    @abstractmethod
    def save_violations(self, load_id: int, violations: list[Violation]) -> None: ...

    @abstractmethod
    def rows(self, load_id: int) -> list[StoredRow]: ...

    @abstractmethod
    def current_rows(self, load_id: int) -> dict[int, bool]:
        """Filas vigentes de la carga y si son válidas."""

    @abstractmethod
    def violations(self, load_id: int) -> list[Violation]: ...

    @abstractmethod
    def replace_violations(self, load_id: int, violations: list[Violation]) -> None:
        """Cambia los errores de las filas vigentes; los de las demás se conservan."""

    @abstractmethod
    def set_valid(self, load_id: int, rows: list[int], is_valid: bool) -> None: ...


class CleanRepository(ABC):
    @abstractmethod
    def save(self, load: LoadInfo, data: CleanData) -> None: ...

    @abstractmethod
    def retire(self, load_id: int, rows: list[int]) -> None:
        """Quita de los datos vigentes las filas que dejaron de ser válidas."""


class ReprocessRepository(ABC):
    @abstractmethod
    def claim(self, reprocess_id: int, status: str, next_status: str) -> ReprocessInfo | None:
        """Cambia el estado si es el esperado; None si otra petición ya lo tomó."""

    @abstractmethod
    def current_loads(self, category_id: int) -> list[StoredLoad]:
        """Cargas vigentes de la categoría que tienen filas guardadas."""

    @abstractmethod
    def compared_loads(self, reprocess_id: int) -> list[StoredLoad]: ...

    @abstractmethod
    def save_load(self, reprocess_id: int, load_id: int, result: LoadComparison) -> None: ...

    @abstractmethod
    def save_problems(self, reprocess_id: int, problems: dict[ProblemKey, tuple[int, int]]) -> None: ...

    @abstractmethod
    def row_count(self, reprocess_id: int, load_id: int) -> int:
        """Filas de la carga que se compararon."""

    @abstractmethod
    def changes(self, reprocess_id: int, load_id: int) -> list[RowChange]: ...

    @abstractmethod
    def set_progress(self, reprocess_id: int, percent: int, message: str) -> None: ...

    @abstractmethod
    def finish(self, reprocess_id: int, status: str, message: str | None = None) -> None: ...

    @abstractmethod
    def fail_running(self, message: str) -> None:
        """Marca como fallidos los reprocesos que quedaron a medias."""


class AuditRepository(ABC):
    @abstractmethod
    def log(
        self,
        user_id: int | None,
        action: str,
        entity_id: str,
        new_value: str,
        module: str = "carga",
        entity: str = "carga",
    ) -> None: ...


class UnitOfWork(ABC):
    """Agrupa los repositorios en una sola transacción: todo se guarda o nada."""

    loads: LoadRepository
    files: FileRepository
    config: ConfigRepository
    raw: RawRepository
    clean: CleanRepository
    reprocess: ReprocessRepository
    audit: AuditRepository

    @abstractmethod
    def __enter__(self) -> "UnitOfWork": ...

    @abstractmethod
    def __exit__(self, exc_type, exc, tb) -> None:
        """Confirma si no hubo error; si lo hubo, revierte todo."""
