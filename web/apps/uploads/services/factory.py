# Arma los servicios del módulo con sus dependencias reales.

from apps.uploads.repositories import LoadRepository
from core.audit import get_audit_logger
from core.infrastructure import DatabaseFileStorage, EltClient

from .execution import ExecutionService
from .uploads import UploadService
from .verification import VerificationService


def upload_service() -> UploadService:
    return UploadService(LoadRepository(), DatabaseFileStorage(), get_audit_logger())


def verification_service() -> VerificationService:
    return VerificationService(EltClient())


def execution_service() -> ExecutionService:
    return ExecutionService(LoadRepository(), EltClient(), get_audit_logger())
