# Revertir un cambio desde la bitácora: vista previa, motivo y confirmación. Solo administrador.

from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render

from apps.audit.models import AuditLog
from apps.audit.services.factory import revert_service
from core.decorators import module_permission_required
from core.modules import Module
from core.permissions import Role
from core.revert import RevertError


@module_permission_required(Module.AUDIT)
def revert_entry(request, pk):
    if request.user.role != Role.ADMIN:
        raise PermissionDenied
    entry = get_object_or_404(AuditLog, pk=pk)
    service = revert_service()
    reason = ""
    if request.method == "POST":
        reason = request.POST.get("motivo", "")
        try:
            service.revert(entry, request.user, reason)
        except RevertError as error:
            messages.error(request, str(error))
        else:
            messages.success(request, "El cambio se revirtió y quedó registrado en la bitácora.")
            return redirect("audit:index")
    context = {"entry": entry, "check": service.check(entry), "reason": reason}
    return render(request, "audit/revert.html", context)
