# Carga de archivos: formulario (HU-15) y verificación previa de la carga pendiente (HU-16).

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from apps.uploads.forms import UploadForm
from apps.uploads.services import NewUpload, closed_periods, period_options, upload_limits, upload_scope
from apps.uploads.services.factory import (
    execution_service,
    no_data_service,
    overlap_service,
    upload_service,
    verification_service,
)
from core.decorators import module_permission_required
from core.infrastructure import EltUnavailableError
from core.models import Category
from core.module_permissions import Action
from core.modules import Module


def _form_data(scope, limits, closed) -> dict:
    """Datos que usa el formulario para habilitar los pasos en orden."""
    return {
        "plants": {plant.pk: plant.name for plant in scope.plants},
        "max_historic": limits.max_historic,
        "historic_left": {
            plant.pk: {c.pk: limits.historic_left(plant.pk, c.pk) for c in scope.categories}
            for plant in scope.plants
        },
        "categories": {
            c.pk: {
                "ready": c.pk in scope.ready_ids,
            }
            for c in scope.categories
        },
        "frequencies": {plant.pk: scope.frequencies_by_plant.get(plant.pk, {}) for plant in scope.plants},
        "frequency_labels": {value: label.lower() for value, label in Category.Frequency.choices},
        "periods": period_options(timezone.localdate()),
        "closed": closed.by_plant(),
        "reopened": closed.reopened_by_plant(),
    }


def _reopened(request, scope, closed):
    """Periodo reabierto que viene en el enlace: planta, categoría y ventana."""
    plant_id, category_id = request.GET.get("plant", ""), request.GET.get("category", "")
    plant = next((item for item in scope.plants if str(item.pk) == plant_id), None)
    category = next((item for item in scope.categories if str(item.pk) == category_id), None)
    if not plant or not category:
        return None
    for window in closed.windows.get((plant.pk, category.pk), []):
        if window.start.isoformat() == request.GET.get("start"):
            return {"plant": plant, "category": category, "window": window}
    return None


@module_permission_required(Module.UPLOADS)
def upload_list(request):
    context = {
        "uploads": upload_service().pending(request.user),
        "executions": execution_service().recent(request.user),
        "periods": no_data_service().recent(request.user),
        "can_execute": request.user.has_module_permission(Module.UPLOADS, Action.EXECUTE),
    }
    return render(request, "uploads/index.html", context)


@module_permission_required(Module.UPLOADS, Action.EXECUTE)
def upload_create(request):
    scope = upload_scope(request.user)
    limits = upload_limits(request.user, [plant.pk for plant in scope.plants])
    closed = closed_periods(request.user, timezone.localdate())
    reopened = _reopened(request, scope, closed)
    initial = {"plants": scope.plants if scope.all_selected else []}
    if reopened:
        window = reopened["window"]
        initial = {
            "plants": [reopened["plant"]],
            "category": reopened["category"],
            "range": {"start": window.start, "end": window.end},
        }
    form = UploadForm(
        request.POST or None,
        request.FILES or None,
        scope=scope,
        limits=limits,
        closed=closed,
        initial=initial,
    )
    if request.method == "POST" and form.is_valid():
        data = form.cleaned_data
        upload = NewUpload(
            plants=data["plants"],
            category=data["category"],
            ranges=data.get("ranges", []),
            is_historic=data["is_historic"],
            file_name=data["file"].name,
            content=data["file"].read(),
        )
        file_id = upload_service().register(upload, request.user)
        messages.success(request, "El archivo se guardó. Todavía no se ha procesado ningún dato.")
        return redirect("uploads:pending", file_id=file_id)
    context = {"form": form, "scope": scope, "reopened": reopened}
    context["form_data"] = _form_data(scope, limits, closed)
    return render(request, "uploads/form.html", context)


def _pending_or_404(request, file_id: int):
    upload = upload_service().find_pending(request.user, file_id)
    if upload is None:
        raise Http404
    return upload


@module_permission_required(Module.UPLOADS)
def upload_pending(request, file_id: int):
    if execution_service().find(request.user, file_id):
        return redirect("uploads:execution", file_id=file_id)
    context = {
        "upload": _pending_or_404(request, file_id),
        "can_execute": request.user.has_module_permission(Module.UPLOADS, Action.EXECUTE),
    }
    return render(request, "uploads/pending.html", context)


@require_GET
@module_permission_required(Module.UPLOADS)
def upload_verification(request, file_id: int):
    """Fragmento que la pantalla de la carga pendiente pide al abrirse."""
    upload = _pending_or_404(request, file_id)
    try:
        result = verification_service().verify(file_id)
    except EltUnavailableError:
        return render(request, "uploads/_verification_failed.html", status=503)
    context = {"upload": upload, "result": result}
    if result.can_run:
        # Las plantas que no vienen en el Excel no pierden sus datos: no se avisan.
        with_rows = {count.load_id for count in result.loads if count.rows}
        loads = [load for load in upload.loads if load.pk in with_rows]
        service = overlap_service()
        context["overlaps"] = service.find(loads, (result.first_date, result.last_date))
        context["reviewed"] = ",".join(str(overlap.load_id) for overlap in service.find(upload.loads))
    return render(request, "uploads/_verification.html", context)


@require_POST
@module_permission_required(Module.UPLOADS, Action.EXECUTE)
def upload_discard(request, file_id: int):
    upload = _pending_or_404(request, file_id)
    upload_service().discard(upload, request.user)
    messages.success(request, f"Se descartó la carga de {upload.file.name}.")
    return redirect("uploads:index")
