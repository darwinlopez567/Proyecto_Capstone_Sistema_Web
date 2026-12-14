# Arma los servicios con sus dependencias reales.

from apps.access.repositories import AccountRepository, ResetCodeRepository, UnlockRequestRepository
from core.audit import get_audit_logger

from .authentication import AuthenticationService
from .password import PasswordService
from .password_reset import PasswordResetService
from .unlock import UnlockService


def authentication_service() -> AuthenticationService:
    return AuthenticationService(AccountRepository(), get_audit_logger())


def password_service() -> PasswordService:
    return PasswordService(AccountRepository(), get_audit_logger())


def password_reset_service() -> PasswordResetService:
    return PasswordResetService(
        AccountRepository(), ResetCodeRepository(), password_service(), get_audit_logger()
    )


def unlock_service() -> UnlockService:
    return UnlockService(AccountRepository(), UnlockRequestRepository(), get_audit_logger())
