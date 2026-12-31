# Datos que el administrador escribe para los indicadores: cómo era antes y qué análisis son patógenos.

from django.contrib import messages
from django.shortcuts import redirect, render

from apps.indicators.forms import BaselineForm, PathogenForm
from apps.indicators.services.factory import baseline_service, pathogen_service
from core.decorators import module_permission_required
from core.module_permissions import Action
from core.modules import Module


@module_permission_required(Module.INDICATORS, Action.CONFIGURE)
def indicator_settings(request):
    baseline, pathogens = baseline_service(), pathogen_service()
    data = request.POST if request.method == "POST" else None
    form = BaselineForm(data, initial=baseline.current())
    pathogen_form = PathogenForm(data, analyses=pathogens.analyses())
    if data is not None and form.is_valid() and pathogen_form.is_valid():
        changes = [
            baseline.save(form.cleaned_data, request.user),
            pathogens.save(list(pathogen_form.cleaned_data["pathogens"]), request.user),
        ]
        if any(changes):
            messages.success(request, "Se guardaron los datos para los indicadores.")
        else:
            messages.info(request, "No había cambios por guardar.")
        return redirect("indicators:settings")
    return render(request, "indicators/settings.html", {"form": form, "groups": pathogen_form.groups()})
