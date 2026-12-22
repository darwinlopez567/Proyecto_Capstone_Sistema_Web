from apps.audit.repositories import AuditLogRepository
from core.audit import get_audit_logger

from .report import AuditReportService
from .revert import RevertService


def audit_report_service() -> AuditReportService:
    return AuditReportService(AuditLogRepository(), get_audit_logger())


def revert_service() -> RevertService:
    return RevertService(get_audit_logger())
