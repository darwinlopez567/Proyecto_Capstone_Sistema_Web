from apps.audit.repositories import AuditLogRepository
from core.audit import get_audit_logger

from .report import AuditReportService


def audit_report_service() -> AuditReportService:
    return AuditReportService(AuditLogRepository(), get_audit_logger())
