# Arma los servicios del módulo con sus dependencias reales.

from apps.users.repositories import UserRepository
from core.audit import get_audit_logger

from .registration import RegistrationService


def registration_service() -> RegistrationService:
    return RegistrationService(UserRepository(), get_audit_logger())
