# Lógica del inicio de sesión: verifica la contraseña, cuenta los intentos
# fallidos y bloquea la cuenta al llegar al límite configurado.

from dataclasses import dataclass
from enum import Enum

from apps.access.repositories import AccountRepository
from core.interfaces import AuditEntry, AuditLogger
from core.parameters import get_int_parameter

MODULE = "acceso"


class LoginStatus(Enum):
    OK = "ok"
    INVALID = "invalid"
    LOCKED = "locked"


@dataclass(frozen=True)
class LoginResult:
    status: LoginStatus
    user: object = None
    remaining_attempts: int | None = None
    just_locked: bool = False


class AuthenticationService:
    def __init__(self, accounts: AccountRepository, audit: AuditLogger):
        self.accounts = accounts
        self.audit = audit

    @staticmethod
    def max_attempts() -> int:
        return get_int_parameter("intentos_fallidos_bloqueo", 3)

    def authenticate(self, email: str, password: str) -> LoginResult:
        user = self.accounts.get_by_email(email)
        if user is None or not user.is_active:
            return LoginResult(LoginStatus.INVALID)
        if user.is_locked:
            return LoginResult(LoginStatus.LOCKED, user)
        if not user.check_password(password):
            return self._fail(user)
        self.accounts.register_success(user)
        self._log(user, "inicio_sesion")
        return LoginResult(LoginStatus.OK, user)

    def _fail(self, user) -> LoginResult:
        attempts = self.accounts.register_failed_attempt(user)
        remaining = max(self.max_attempts() - attempts, 0)
        self._log(user, "intento_fallido", f"intentos={attempts}")
        if remaining == 0:
            self.accounts.lock(user)
            self._log(user, "cuenta_bloqueada")
            return LoginResult(LoginStatus.LOCKED, user, 0, just_locked=True)
        return LoginResult(LoginStatus.INVALID, user, remaining)

    def logout(self, user, reason: str) -> None:
        self._log(user, reason)

    def _log(self, user, action: str, detail: str | None = None) -> None:
        self.audit.log(AuditEntry(user.pk, MODULE, action, "usuario", str(user.pk), new_value=detail))
