# Solicitudes de reapertura de periodos cerrados (HU-23).

from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.history.forms import ReopeningForm
from apps.history.models import ReopeningRequest
from apps.history.services import AlreadyRequestedError, NewRequest, window_end
from apps.history.services.factory import reopening_service
from apps.uploads.services import upload_scope
from core.decorators import module_permission_required, role_required
from core.module_permissions import Action
from core.modules import Module
from core.permissions import Role

PAGE_SIZE = 20
ALL = "todas"
STATUS_TABS = [(value, f"{label}s") for value, label in ReopeningRequest.Status.choices]


def _can_request(user) -> bool:
    # Al administrador no se le cierra ningún periodo.
    return user.role != Role.ADMIN and user.has_module_permission(Module.REOPENINGS, Action.EXECUTE)


@module_permission_required(Module.REOPENINGS)
def reopening_list(request):
    """Solicitudes de las plantas del usuario."""
    if request.user.role == Role.ADMIN:
        return redirect("monitoring:reopening_inbox")
    tabs = [(ALL, "Todas"), *STATUS_TABS]
    return _render_list(request, "history/reopenings.html", tabs)


@role_required(Role.ADMIN)
def reopening_inbox(request):
    """Solicitudes de todas las plantas: solo las ve el administrador."""
    tabs = [*STATUS_TABS, (ALL, "Todas")]
    return _render_list(request, "history/reopening_inbox.html", tabs)


def _render_list(request, template: str, tabs: list[tuple[str, str]]):
    # Sin filtro se abre la primera pestaña de estado.
    status = request.GET.get("estado", "")
    if status not in dict(tabs):
        status = tabs[0][0]
    requests = reopening_service().requests.visible_to(request.user)
    if status != ALL:
        requests = requests.filter(status=status)
    page = Paginator(requests, PAGE_SIZE).get_page(request.GET.get("pagina"))
    context = {
        "page": page,
        "requests": page.object_list,
        "tabs": tabs,
        "status": status,
        "query": f"estado={status}",
        "can_request": _can_request(request.user),
        "can_load": request.user.role != Role.ADMIN
        and request.user.has_module_permission(Module.UPLOADS, Action.EXECUTE),
        "can_answer": request.user.role == Role.ADMIN,
        "window_end": window_end(timezone.localdate()),
    }
    return render(request, template, context)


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
