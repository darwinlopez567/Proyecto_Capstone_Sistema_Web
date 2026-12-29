# Arma los servicios del módulo con sus dependencias reales.

from apps.monitoring.repositories import ScheduleRepository
from core.audit import get_audit_logger
from core.repositories import CatalogRepository

from .schedules import ScheduleService


def schedule_service() -> ScheduleService:
    return ScheduleService(ScheduleRepository(), CatalogRepository(), get_audit_logger())
