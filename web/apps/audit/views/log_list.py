# Consulta de la bitácora con filtros; solo lectura.

from django.core.paginator import Paginator
from django.shortcuts import render

from apps.audit.forms import AuditFilterForm
from apps.audit.models import AuditLog
from apps.audit.repositories import AuditLogRepository
from core.decorators import module_permission_required
from core.modules import Module
from core.permissions import Role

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
    if request.user.role == Role.ADMIN:
        ids = [entry.pk for entry in page.object_list]
        reverted = AuditLog.objects.filter(reverts_id__in=ids).values_list("reverts_id", flat=True)
        context |= {"can_revert": True, "reverted": set(reverted)}
    return render(request, "audit/index.html", context)
