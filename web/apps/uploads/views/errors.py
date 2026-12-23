# Archivos con errores (HU-18): lista, vista previa y descarga.

import io

from django.core.paginator import Paginator
from django.http import FileResponse, Http404
from django.shortcuts import render
from django.views.decorators.http import require_GET

from apps.uploads.forms import ErrorFileFilterForm, ErrorFilterForm
from apps.uploads.repositories import ErrorFileRepository
from apps.uploads.services.factory import error_file_service
from core.decorators import module_permission_required
from core.modules import Module

FILES_PER_PAGE = 20
ERRORS_PER_PAGE = 25


def _page(request, items, size: int) -> dict:
    query = request.GET.copy()
    query.pop("pagina", None)
    page = Paginator(items, size).get_page(request.GET.get("pagina"))
    return {"page": page, "query": query.urlencode()}


@require_GET
@module_permission_required(Module.ERRORS)
def error_list(request):
    form = ErrorFileFilterForm(request.GET or None, user=request.user)
    context = _page(request, ErrorFileRepository().search(request.user, **form.criteria()), FILES_PER_PAGE)
    files = error_file_service().describe(list(context["page"].object_list))
    return render(request, "uploads/errors.html", context | {"form": form, "files": files})


@require_GET
@module_permission_required(Module.ERRORS)
def error_detail(request, load_id: int):
    error_file = error_file_service().find(request.user, load_id)
    if error_file is None:
        raise Http404
    repository = ErrorFileRepository()
    form = ErrorFilterForm(request.GET or None, columns=repository.columns(load_id))
    context = _page(request, repository.errors(load_id, **form.criteria()), ERRORS_PER_PAGE)
    context |= {"file": error_file, "form": form, "frequent": repository.most_frequent(load_id)}
    return render(request, "uploads/error_detail.html", context)


@require_GET
@module_permission_required(Module.ERRORS)
def error_download(request, load_id: int):
    file = error_file_service().download(request.user, load_id)
    if file is None:
        raise Http404
    return FileResponse(
        io.BytesIO(file.content), as_attachment=True, filename=file.name, content_type=file.content_type
    )
