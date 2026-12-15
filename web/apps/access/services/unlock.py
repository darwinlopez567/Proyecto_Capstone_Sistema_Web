# Solicitud de desbloqueo: queda registrada y se avisa por correo a los administradores.

from apps.access.repositories import AccountRepository, UnlockRequestRepository
from core.interfaces import AuditEntry, AuditLogger
from core.services import queue_email

MODULE = "acceso"


class UnlockService:
    def __init__(self, accounts: AccountRepository, requests: UnlockRequestRepository, audit: AuditLogger):
        self.accounts = accounts
        self.requests = requests
        self.audit = audit

    def pending_request(self, user):
        return self.requests.pending_for(user)

    def request_unlock(self, user, reason: str):
        """Crea la solicitud si no hay otra pendiente y avisa a los administradores."""
        existing = self.requests.pending_for(user)
        if existing is not None or not user.is_locked:
            return existing
        request = self.requests.add(user=user, reason=reason.strip())
        admins = self.accounts.admin_emails()
        if admins:
            queue_email(admins, "Solicitud de desbloqueo de cuenta", "unlock_request", {"request": request})
        self.audit.log(
            AuditEntry(
                user.pk, MODULE, "solicitud_desbloqueo", "usuario", str(user.pk), new_value=reason or None
            )
        )
        return request

    def unlock(self, user, admin) -> None:
        """Desbloquea la cuenta y da por atendidas sus solicitudes pendientes."""
        self.accounts.unlock(user)
        self.requests.close_pending(user, admin)
        self.audit.log(AuditEntry(admin.pk, MODULE, "desbloqueo_cuenta", "usuario", str(user.pk)))

    def reject(self, request, admin) -> None:
        """Rechaza la solicitud: la cuenta sigue bloqueada y se avisa al usuario."""
        self.requests.reject(request, admin)
        queue_email(
            [request.user.email], "Solicitud de desbloqueo rechazada", "unlock_rejected", {"request": request}
        )
        self.audit.log(AuditEntry(admin.pk, MODULE, "rechazar_desbloqueo", "usuario", str(request.user.pk)))
