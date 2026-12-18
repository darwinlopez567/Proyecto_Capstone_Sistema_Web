# Descarga de la bitácora como informe PDF, por mes, rango de fechas o completa.

from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone

from apps.audit.forms import AuditReportForm
from apps.audit.services.factory import audit_report_service
from core.decorators import module_permission_required
from core.modules import Module


@module_permission_required(Module.AUDIT)
def log_report(request):
    form = AuditReportForm(request.GET if "period" in request.GET else None)
    if form.is_bound and form.is_valid():
        data = form.cleaned_data
        content = audit_report_service().build(request.user, form.criteria(), data["label"], form.filters())
        name = f"bitacora_{timezone.localdate():%Y%m%d}.pdf"
        response = HttpResponse(content, content_type="application/pdf")
        response["Content-Disposition"] = f'attachment; filename="{name}"'
        return response
    return render(request, "audit/report.html", {"form": form})
