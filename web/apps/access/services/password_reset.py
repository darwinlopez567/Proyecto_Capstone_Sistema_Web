# Recuperación de contraseña con un código de 6 dígitos enviado por correo.
# El código es de un solo uso, vence y admite pocos intentos.

import secrets
from dataclasses import dataclass
from datetime import timedelta
from enum import Enum

from django.contrib.auth.hashers import check_password, make_password
from django.utils import timezone

from apps.access.repositories import AccountRepository, ResetCodeRepository
from core.interfaces import AuditEntry, AuditLogger
from core.parameters import get_int_parameter
from core.services import queue_email

from .password import PasswordService


class CodeStatus(Enum):
    VALID = "valid"
    INVALID = "invalid"
    EXPIRED = "expired"
    TOO_MANY_ATTEMPTS = "too_many_attempts"


@dataclass(frozen=True)
class CodeCheck:
    status: CodeStatus
    user: object = None
    remaining_attempts: int | None = None


class PasswordResetService:
    def __init__(
        self,
        accounts: AccountRepository,
        codes: ResetCodeRepository,
        passwords: PasswordService,
        audit: AuditLogger,
    ):
        self.accounts = accounts
        self.codes = codes
        self.passwords = passwords
        self.audit = audit

    @staticmethod
    def minutes_valid() -> int:
        return get_int_parameter("minutos_vigencia_codigo", 10)

    @staticmethod
    def resend_seconds() -> int:
        return get_int_parameter("segundos_reenvio_codigo", 60)

    @staticmethod
    def max_attempts() -> int:
        return get_int_parameter("intentos_codigo_recuperacion", 5)

    def seconds_to_resend(self, email: str) -> int:
        user = self.accounts.get_by_email(email)
        last = self.codes.latest(user) if user else None
        if last is None:
            return 0
        elapsed = (timezone.now() - last.created_at).total_seconds()
        return max(int(self.resend_seconds() - elapsed), 0)

    def request_code(self, email: str) -> None:
        """Envía un código si el correo pertenece a una cuenta activa; no revela si existe."""
        user = self.accounts.get_by_email(email)
        if user is None or not user.is_active or self.seconds_to_resend(email) > 0:
            return
        self.codes.invalidate_all(user)
        code = f"{secrets.randbelow(10**6):06d}"
        minutes = self.minutes_valid()
        self.codes.add(
            user=user, code_hash=make_password(code), expires_at=timezone.now() + timedelta(minutes=minutes)
        )
        queue_email(
            [user.email],
            "Código para recuperar su contraseña",
            "password_reset_code",
            {"user": user, "code": code, "minutes": minutes},
        )
        self._log(user, "solicitud_recuperacion")

    def verify_code(self, email: str, code: str) -> CodeCheck:
        user = self.accounts.get_by_email(email)
        latest = self.codes.latest(user) if user else None
        if latest is None or latest.used_at is not None:
            return CodeCheck(CodeStatus.INVALID)
        if not latest.is_active:
            return CodeCheck(CodeStatus.EXPIRED)
        if check_password(code, latest.code_hash):
            self.codes.mark_used(latest)
            return CodeCheck(CodeStatus.VALID, user)
        attempts = self.codes.register_attempt(latest)
        remaining = self.max_attempts() - attempts
        if remaining <= 0:
            self.codes.mark_used(latest)
            return CodeCheck(CodeStatus.TOO_MANY_ATTEMPTS)
        return CodeCheck(CodeStatus.INVALID, remaining_attempts=remaining)

    def reset_password(self, user, new_password: str) -> None:
        self.passwords.change(user, new_password, action="recuperacion_contrasena")

    def _log(self, user, action: str) -> None:
        self.audit.log(AuditEntry(user.pk, "acceso", action, "usuario", str(user.pk)))
