# Solicitudes de reapertura de periodos cerrados (HU-23).

from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.history.forms import ReopeningForm
from apps.history.models import ReopeningRequest
from apps.history.services import AlreadyRequestedError, NewRequest
from apps.history.services.factory import reopening_service
from apps.uploads.services import upload_scope
from core.decorators import module_permission_required
from core.module_permissions import Action
from core.modules import Module
from core.permissions import Role

PAGE_SIZE = 20


def _can_request(user) -> bool:
    # Al administrador no se le cierra ningún periodo.
    return user.role != Role.ADMIN and user.has_module_permission(Module.REOPENINGS, Action.EXECUTE)


@module_permission_required(Module.REOPENINGS)
def reopening_list(request):
    requests = reopening_service().requests.visible_to(request.user)
    status = request.GET.get("estado", "")
    if status in ReopeningRequest.Status.values:
        requests = requests.filter(status=status)
    else:
        status = ""
    page = Paginator(requests, PAGE_SIZE).get_page(request.GET.get("pagina"))
    context = {
        "page": page,
        "requests": page.object_list,
        "tabs": [("", "Todas"), *ReopeningRequest.Status.choices],
        "status": status,
        "query": f"estado={status}" if status else "",
        "can_request": _can_request(request.user),
    }
    return render(request, "history/reopenings.html", context)


@module_permission_required(Module.REOPENINGS, Action.EXECUTE)
def reopening_create(request):
    service = reopening_service()
    available = service.available(request.user, upload_scope(request.user), timezone.localdate())
    initial = {key: request.GET[key] for key in ("plant", "category", "period") if key in request.GET}
    form = ReopeningForm(request.POST or None, available=available, initial=initial)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        new = NewRequest(data["plant"], data["category"], data["start"], data["end"], data["reason"])
        try:
            service.request(new, request.user)
        except AlreadyRequestedError:
            form.add_error("period", "Otra persona acaba de pedir la reapertura de este periodo.")
        else:
            messages.success(request, "Se envió la solicitud. El administrador la revisará.")
            return redirect("monitoring:reopenings")
    context = {"form": form, "is_admin": request.user.role == Role.ADMIN}
    return render(request, "history/reopening_form.html", context)


@require_POST
@module_permission_required(Module.REOPENINGS, Action.EXECUTE)
def reopening_cancel(request, request_id: int):
    service = reopening_service()
    item = get_object_or_404(service.requests.visible_to(request.user), pk=request_id)
    if service.can_cancel(item, request.user) and service.cancel(item, request.user):
        messages.success(request, "Se canceló la solicitud.")
    else:
        messages.error(request, "Solo puede cancelar sus propias solicitudes que sigan pendientes.")
    return redirect("monitoring:reopenings")
