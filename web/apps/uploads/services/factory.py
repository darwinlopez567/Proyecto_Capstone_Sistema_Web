# Arma los servicios del módulo con sus dependencias reales.

from apps.uploads.repositories import (
    DeliveryRepository,
    ErrorFileRepository,
    LoadRepository,
    NoDataRepository,
    OriginalFileRepository,
)
from core.audit import get_audit_logger
from core.infrastructure import DatabaseFileStorage, EltClient
from core.repositories import CatalogRepository
from core.services import queue_email

from .deliveries import DeliveryService
from .error_emails import ErrorEmailService
from .error_files import ErrorFileService
from .execution import ExecutionService
from .no_data import NoDataService
from .overlaps import OverlapService
from .retention import RetentionService
from .uploads import UploadService
from .verification import VerificationService


def upload_service() -> UploadService:
    return UploadService(LoadRepository(), DatabaseFileStorage(), get_audit_logger())


def verification_service() -> VerificationService:
    return VerificationService(EltClient())


def error_file_service() -> ErrorFileService:
    return ErrorFileService(ErrorFileRepository(), DatabaseFileStorage(), get_audit_logger())


def error_email_service() -> ErrorEmailService:
    return ErrorEmailService(ErrorFileRepository(), error_file_service(), queue_email)


def execution_service() -> ExecutionService:
    return ExecutionService(LoadRepository(), EltClient(), get_audit_logger())


def delivery_service() -> DeliveryService:
    return DeliveryService(DeliveryRepository(), CatalogRepository())


def no_data_service() -> NoDataService:
    return NoDataService(NoDataRepository(), get_audit_logger())


def retention_service() -> RetentionService:
    return RetentionService(OriginalFileRepository(), get_audit_logger())


def overlap_service() -> OverlapService:
    return OverlapService(LoadRepository())
