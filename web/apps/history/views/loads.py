# Histórico de cargas (HU-21) y descarga del archivo original.

import io

from django.core.paginator import Paginator
from django.http import FileResponse, Http404
from django.shortcuts import render

from apps.history.forms import HistoryFilterForm
from apps.history.repositories import LoadHistoryRepository
from apps.history.services.factory import history_service
from core.decorators import module_permission_required
from core.modules import Module
from core.permissions import Role

PAGE_SIZE = 20


@module_permission_required(Module.HISTORY)
def load_list(request):
    form = HistoryFilterForm(request.GET or None, user=request.user)
    loads = LoadHistoryRepository().search(request.user, **form.criteria())
    page = Paginator(loads, PAGE_SIZE).get_page(request.GET.get("pagina"))
    query = request.GET.copy()
    query.pop("pagina", None)
    context = {
        "form": form,
        "page": page,
        "rows": history_service().describe(request.user, list(page.object_list)),
        "query": query.urlencode(),
        "can_combine": request.user.role == Role.ADMIN,
    }
    return render(request, "history/index.html", context)


@module_permission_required(Module.HISTORY)
def download_original(request, load_id: int):
    file = history_service().original(request.user, load_id)
    if file is None:
        raise Http404
    return FileResponse(
        io.BytesIO(file.content), as_attachment=True, filename=file.name, content_type=file.content_type
    )
