# Cierre de periodos y conservación de archivos (HU-25).

from django.contrib import messages
from django.shortcuts import redirect, render

from apps.monitoring.forms import SettingsForm
from apps.monitoring.services.factory import settings_service
from apps.uploads.services.factory import retention_service
from core.decorators import module_permission_required
from core.module_permissions import Action
from core.modules import Module


@module_permission_required(Module.MONITORING, Action.CONFIGURE)
def closing_settings(request):
    service = settings_service()
    form = SettingsForm(request.POST or None, initial=service.current())
    if request.method == "POST" and form.is_valid():
        if service.save(form.cleaned_data, request.user):
            messages.success(request, "Se guardó la configuración. Se aplica en menos de un minuto.")
        else:
            messages.info(request, "No había cambios por guardar.")
        return redirect("monitoring:settings")
    return render(request, "monitoring/settings.html", {"form": form, "usage": retention_service().usage()})
