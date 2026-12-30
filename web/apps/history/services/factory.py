# Arma los servicios del módulo con sus dependencias reales.

from apps.history.repositories import CombinedRepository, LoadHistoryRepository
from core.audit import get_audit_logger
from core.infrastructure import DatabaseFileStorage

from .combined import CombinedService
from .history import LoadHistoryService


def history_service() -> LoadHistoryService:
    return LoadHistoryService(LoadHistoryRepository(), DatabaseFileStorage(), get_audit_logger())


def combined_service() -> CombinedService:
    return CombinedService(CombinedRepository(), get_audit_logger())
