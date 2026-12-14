# Arma los servicios con sus dependencias reales.

from apps.access.repositories import AccountRepository, ResetCodeRepository
from core.audit import get_audit_logger

from .authentication import AuthenticationService
from .password import PasswordService
from .password_reset import PasswordResetService


def authentication_service() -> AuthenticationService:
    return AuthenticationService(AccountRepository(), get_audit_logger())


def password_service() -> PasswordService:
    return PasswordService(AccountRepository(), get_audit_logger())


def password_reset_service() -> PasswordResetService:
    return PasswordResetService(
        AccountRepository(), ResetCodeRepository(), password_service(), get_audit_logger()
    )
