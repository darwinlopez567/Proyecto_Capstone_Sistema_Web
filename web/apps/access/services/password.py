# Cambio de contraseña: guarda el hash nuevo y lo registra en la bitácora.

from apps.access.repositories import AccountRepository
from core.interfaces import AuditEntry, AuditLogger

MODULE = "acceso"


class PasswordService:
    def __init__(self, accounts: AccountRepository, audit: AuditLogger):
        self.accounts = accounts
        self.audit = audit

    def change(self, user, new_password: str, action: str = "cambio_contrasena") -> None:
        first_login = user.must_change_password
        self.accounts.set_password(user, new_password)
        detail = "primer ingreso" if first_login else None
        self.audit.log(AuditEntry(user.pk, MODULE, action, "usuario", str(user.pk), new_value=detail))
