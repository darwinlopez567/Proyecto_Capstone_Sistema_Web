# Respuesta del administrador a las solicitudes de reapertura (HU-24).

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.history.forms import RejectionForm
from apps.history.services.factory import reopening_service
from core.decorators import role_required
from core.permissions import Role

INBOX = "monitoring:reopening_inbox"
ANSWERED = "Esta solicitud ya fue respondida o la planta la canceló."


@require_POST
@role_required(Role.ADMIN)
def reopening_approve(request, request_id: int):
    service = reopening_service()
    item = get_object_or_404(service.requests.visible_to(request.user), pk=request_id)
    until = service.approve(item, request.user, timezone.localdate())
    if until:
        text = f"Se reabrió {item} hasta el {until:%d/%m/%Y}."
        messages.success(request, text)
    else:
        messages.error(request, ANSWERED)
    return redirect(INBOX)


@role_required(Role.ADMIN)
def reopening_reject(request, request_id: int):
    service = reopening_service()
    item = get_object_or_404(service.requests.visible_to(request.user), pk=request_id)
    if not item.is_pending:
        messages.error(request, ANSWERED)
        return redirect(INBOX)
    form = RejectionForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        if service.reject(item, request.user, form.cleaned_data["answer"]):
            messages.success(request, "Se rechazó la solicitud. La planta verá su respuesta.")
        else:
            messages.error(request, ANSWERED)
        return redirect(INBOX)
    return render(request, "history/reopening_reject.html", {"form": form, "item": item})
