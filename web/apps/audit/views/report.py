# Descarga de la bitácora como informe PDF, por mes, rango de fechas o completa.

from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from apps.audit.forms import AuditReportForm
from apps.audit.repositories import AuditLogRepository
from apps.audit.services.factory import audit_report_service
from core.decorators import module_permission_required
from core.modules import Module


def _from_list(params) -> dict:
    """Los filtros elegidos en la bitácora llegan ya puestos en el informe."""
    names = ("user", "module", "action", "date_from", "date_to")
    initial = {name: params[name] for name in names if params.get(name)}
    if "date_from" in initial or "date_to" in initial:
        initial["period"] = "rango"
        initial.setdefault("date_to", timezone.localdate().isoformat())
    elif initial:
        initial["period"] = "todo"
    return initial


@module_permission_required(Module.AUDIT)
def log_report(request):
    actions = AuditLogRepository().used_actions()
    if "period" in request.GET:
        form = AuditReportForm(request.GET, actions=actions)
    else:
        form = AuditReportForm(initial=_from_list(request.GET), actions=actions)
    if form.is_bound and form.is_valid():
        data = form.cleaned_data
        content = audit_report_service().build(request.user, form.criteria(), data["label"], form.filters())
        name = f"bitacora_{timezone.localdate():%Y%m%d}.pdf"
        response = HttpResponse(content, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        return response
    return render(request, "audit/report.html", {"form": form})
