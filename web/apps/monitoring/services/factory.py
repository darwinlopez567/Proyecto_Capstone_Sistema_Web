# Arma los servicios del módulo con sus dependencias reales.

from apps.monitoring.repositories import ScheduleRepository
from apps.uploads.services.factory import delivery_service, no_data_service
from core.audit import get_audit_logger
from core.repositories import CatalogRepository
from core.services.settings import SettingsService
from core.system_settings import CLOSING

from .board import BoardService
from .schedules import ScheduleService


def schedule_service() -> ScheduleService:
    return ScheduleService(ScheduleRepository(), CatalogRepository(), get_audit_logger())


def board_service() -> BoardService:
    return BoardService(delivery_service(), no_data_service(), CatalogRepository())


def settings_service() -> SettingsService:
    return SettingsService(CLOSING, get_audit_logger())
