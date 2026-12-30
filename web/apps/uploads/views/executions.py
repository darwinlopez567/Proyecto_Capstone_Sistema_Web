# Ejecución de una carga (HU-17): la inicia, muestra su avance y su resultado.

from django.contrib import messages
from django.http import Http404
from django.shortcuts import redirect, render
from django.views.decorators.http import require_GET, require_POST

from apps.uploads.services import ExecutionNotAllowedError
from apps.uploads.services.factory import execution_service, overlap_service, upload_service
from core.decorators import module_permission_required
from core.infrastructure import EltUnavailableError
from core.module_permissions import Action
from core.modules import Module


def _start(request, upload) -> None:
    try:
        execution_service().start(upload, request.user)
    except ExecutionNotAllowedError as error:
        messages.error(request, str(error))
    except EltUnavailableError:
        messages.error(
            request,
            "El servicio de procesamiento no respondió. No se cargó nada; intente de nuevo en un momento.",
        )


@require_POST
@module_permission_required(Module.UPLOADS, Action.EXECUTE)
def upload_execute(request, file_id: int):
    upload = upload_service().find_pending(request.user, file_id)
    if upload is not None and overlap_service().appeared(upload.loads, request.POST.get("reviewed", "")):
        messages.warning(
            request,
            "Alguien cargó datos de esas fechas mientras usted revisaba. Lea el aviso antes de ejecutar.",
        )
    elif upload is not None:
        _start(request, upload)
    # La pantalla de la carga pendiente lleva a la ejecución si ya empezó.
    return redirect("uploads:pending", file_id=file_id)


def _execution_or_404(request, file_id: int):
    execution = execution_service().find(request.user, file_id)
    if execution is None:
        raise Http404
    return execution


def _context(request, file_id: int) -> dict:
    return {
        "upload": _execution_or_404(request, file_id),
        "can_execute": request.user.has_module_permission(Module.UPLOADS, Action.EXECUTE),
        "can_see_errors": request.user.has_module_permission(Module.ERRORS),
    }


@require_GET
@module_permission_required(Module.UPLOADS)
def execution_detail(request, file_id: int):
    return render(request, "uploads/execution.html", _context(request, file_id))


@require_GET
@module_permission_required(Module.UPLOADS)
def execution_status(request, file_id: int):
    """Fragmento que la pantalla pide cada pocos segundos mientras se ejecuta."""
    return render(request, "uploads/_execution.html", _context(request, file_id))


@require_POST
@module_permission_required(Module.UPLOADS, Action.EXECUTE)
def execution_retry(request, file_id: int):
    execution = _execution_or_404(request, file_id)
    if execution.can_retry:
        _start(request, execution)
    return redirect("uploads:execution", file_id=file_id)
