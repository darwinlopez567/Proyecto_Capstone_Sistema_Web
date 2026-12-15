# Consulta de la bitácora con filtros; solo lectura.

from django.core.paginator import Paginator
from django.shortcuts import render

from apps.audit.forms import AuditFilterForm
from apps.audit.repositories import AuditLogRepository
from core.decorators import module_permission_required
from core.modules import Module

PAGE_SIZE = 25


@module_permission_required(Module.AUDIT)
def log_list(request):
    repository = AuditLogRepository()
    form = AuditFilterForm(request.GET or None, actions=repository.used_actions())
    entries = repository.search(**form.criteria())
    page = Paginator(entries, PAGE_SIZE).get_page(request.GET.get("pagina"))
    query = request.GET.copy()
    query.pop("pagina", None)
    context = {"form": form, "page": page, "query": query.urlencode()}
    return render(request, "audit/index.html", context)
