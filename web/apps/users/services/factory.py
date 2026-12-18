# Arma los servicios del módulo con sus dependencias reales.

from apps.access.services.factory import unlock_service
from apps.users.repositories import UserRepository
from core.audit import get_audit_logger

from .account_admin import AccountAdminService
from .initial_admin import InitialAdminService
from .permissions import PermissionService
from .registration import RegistrationService


def registration_service() -> RegistrationService:
    return RegistrationService(UserRepository(), get_audit_logger())


def permission_service() -> PermissionService:
    return PermissionService(UserRepository(), get_audit_logger())


def account_admin_service() -> AccountAdminService:
    return AccountAdminService(UserRepository(), unlock_service(), get_audit_logger())


def initial_admin_service() -> InitialAdminService:
    return InitialAdminService(get_audit_logger())
