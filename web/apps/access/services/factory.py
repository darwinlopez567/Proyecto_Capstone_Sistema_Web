# Arma los servicios con sus dependencias reales.

from apps.access.repositories import AccountRepository
from core.audit import get_audit_logger

from .authentication import AuthenticationService
from .password import PasswordService


def authentication_service() -> AuthenticationService:
    return AuthenticationService(AccountRepository(), get_audit_logger())


def password_service() -> PasswordService:
    return PasswordService(AccountRepository(), get_audit_logger())
