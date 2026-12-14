# Arma los servicios con sus dependencias reales.

from apps.access.repositories import AccountRepository
from core.audit import get_audit_logger

from .authentication import AuthenticationService


def authentication_service() -> AuthenticationService:
    return AuthenticationService(AccountRepository(), get_audit_logger())
