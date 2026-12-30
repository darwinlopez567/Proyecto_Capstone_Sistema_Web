# Declaración de periodos sin datos (HU-19).

from django.contrib import messages
from django.core.paginator import Paginator
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.uploads.forms import NoDataForm
from apps.uploads.services import AlreadyDeclaredError, NewDeclaration, closed_periods, upload_scope
from apps.uploads.services.factory import delivery_service, no_data_service
from core.decorators import module_permission_required
from core.module_permissions import Action
from core.modules import Module

PAGE_SIZE = 20


@module_permission_required(Module.UPLOADS)
def no_data_list(request):
    page = Paginator(no_data_service().history(request.user), PAGE_SIZE).get_page(request.GET.get("pagina"))
    context = {
        "page": page,
        "periods": page.object_list,
        "can_execute": request.user.has_module_permission(Module.UPLOADS, Action.EXECUTE),
    }
    return render(request, "uploads/no_data.html", context)


@module_permission_required(Module.UPLOADS, Action.EXECUTE)
def no_data_create(request):
    scope = upload_scope(request.user)
    form = NoDataForm(
        request.POST or None,
        scope=scope,
        frequencies=scope.frequencies_by_plant,
        deliveries=delivery_service(),
        closed=closed_periods(request.user, timezone.localdate()),
    )
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        declaration = NewDeclaration(
            data["plants"], data["category"], data["start"], data["end"], data["reason"]
        )
        try:
            no_data_service().declare(declaration, request.user)
        except AlreadyDeclaredError:
            form.add_error("period", "Otra persona acaba de declarar este periodo.")
        else:
            messages.success(request, "Se registró el periodo sin datos. No contará como entrega faltante.")
            return redirect("uploads:no_data")
    return render(request, "uploads/no_data_form.html", {"form": form, "scope": scope})


@require_POST
@module_permission_required(Module.UPLOADS, Action.EXECUTE)
def no_data_cancel(request, period_id: int):
    service = no_data_service()
    period = get_object_or_404(service.history(request.user), pk=period_id)
    if service.can_cancel(period, request.user) and service.cancel(period, request.user):
        messages.success(request, "Se anuló la declaración. El periodo vuelve a estar pendiente de entrega.")
    else:
        messages.error(request, "Solo puede anular sus propias declaraciones que sigan activas.")
    return redirect("uploads:no_data")
