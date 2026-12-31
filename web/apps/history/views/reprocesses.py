# Reproceso con otra versión de reglas (HU-22), solo para el administrador.

from django.contrib import messages
from django.core.paginator import Paginator
from django.http import FileResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from apps.history.forms import ChangedRowsForm, ReprocessForm
from apps.history.services import ReprocessRunningError
from apps.history.services.factory import reprocess_service
from core.decorators import role_required
from core.infrastructure import XLSX_CONTENT_TYPE, EltUnavailableError
from core.permissions import Role

PAGE_SIZE = 20


@role_required(Role.ADMIN)
def reprocess_list(request):
    """Elegir categoría y versión, y los reprocesos anteriores."""
    service = reprocess_service()
    options = service.options()
    initial = {key: request.GET[key] for key in ("category", "version") if key in request.GET}
    form = ReprocessForm(request.POST or None, options=options, initial=initial)
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        try:
            reprocess = service.start(data["category"], data["version"], request.user)
        except ReprocessRunningError:
            form.add_error(
                "category", "Esta categoría ya tiene un reproceso en marcha. Espere a que termine."
            )
        else:
            return redirect("history:reprocess", reprocess_id=reprocess.pk)
    page = Paginator(service.reprocesses.all(), PAGE_SIZE).get_page(request.GET.get("pagina"))
    context = {"form": form, "options": options, "page": page, "reprocesses": page.object_list}
    return render(request, "history/reprocesses.html", context)


def _find(reprocess_id: int):
    return get_object_or_404(reprocess_service().reprocesses.all(), pk=reprocess_id)


@require_GET
@role_required(Role.ADMIN)
def reprocess_detail(request, reprocess_id: int):
    service, reprocess = reprocess_service(), _find(reprocess_id)
    comparison = None if reprocess.is_running else service.comparison(reprocess)
    context = {"reprocess": reprocess, "comparison": comparison}
    if comparison and comparison.has_changes:
        plant_ids = {item.load.plant_id for item in service.reprocesses.loads(reprocess)}
        form = ChangedRowsForm(request.GET, plant_ids=plant_ids)
        rows = service.reprocesses.changed_rows(reprocess, **form.criteria())
        page = Paginator(rows, PAGE_SIZE).get_page(request.GET.get("pagina"))
        query = request.GET.copy()
        query.pop("pagina", None)
        context |= {
            "form": form,
            "page": page,
            "rows": service.describe_rows(page.object_list),
            "query": query.urlencode(),
        }
    return render(request, "history/reprocess.html", context)


@require_GET
@role_required(Role.ADMIN)
def reprocess_status(request, reprocess_id: int):
    """Fragmento con el avance que la pantalla pide cada pocos segundos."""
    return render(request, "history/_reprocess_progress.html", {"reprocess": _find(reprocess_id)})


@require_POST
@role_required(Role.ADMIN)
def reprocess_apply(request, reprocess_id: int):
    reprocess = _find(reprocess_id)
    if not reprocess.is_compared:
        messages.error(request, "Esta comparación ya se aplicó o se descartó.")
    else:
        try:
            reprocess_service().apply(reprocess, request.user)
        except EltUnavailableError:
            messages.error(
                request,
                "El servicio de procesamiento no respondió. No se cambió nada; intente de nuevo.",
            )
    return redirect("history:reprocess", reprocess_id=reprocess.pk)


@require_POST
@role_required(Role.ADMIN)
def reprocess_discard(request, reprocess_id: int):
    reprocess = _find(reprocess_id)
    if reprocess_service().discard(reprocess, request.user):
        messages.success(request, "Se descartó la comparación. Los datos no cambiaron.")
    else:
        messages.error(request, "Esta comparación ya se aplicó o se descartó.")
    return redirect("history:reprocesses")


@require_GET
@role_required(Role.ADMIN)
def reprocess_download(request, reprocess_id: int):
    reprocess = _find(reprocess_id)
    file = reprocess_service().export(reprocess, request.user)
    name = f"Reproceso {reprocess.category.name} v{reprocess.rule_version.number} {timezone.localdate()}.xlsx"
    return FileResponse(file, as_attachment=True, filename=name, content_type=XLSX_CONTENT_TYPE)
