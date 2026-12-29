# Calendario de entregas: frecuencia y plazo por categoría, con excepciones por planta (HU-26).

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render

from apps.monitoring.forms import ScheduleForm
from apps.monitoring.repositories import ScheduleRepository
from apps.monitoring.services.factory import schedule_service
from core.decorators import module_permission_required
from core.module_permissions import Action
from core.modules import Module
from core.repositories import CatalogRepository

can_configure = module_permission_required(Module.MONITORING, Action.CONFIGURE)


@can_configure
def schedule_list(request):
    return render(request, "monitoring/schedules.html", {"rows": schedule_service().summary()})


@can_configure
def schedule_edit(request, category_id: int):
    repository = ScheduleRepository()
    category = get_object_or_404(repository.categories(), pk=category_id)
    plants = list(CatalogRepository().active_plants())
    form = ScheduleForm(request.POST or None, schedule=repository.get(category.pk), plants=plants)
    if request.method == "POST" and form.is_valid():
        changed = schedule_service().save(category, form.general.rule(), form.plant_rules(), request.user)
        if changed:
            messages.success(request, f"Se guardó el calendario de entregas de {category.name}.")
        else:
            messages.info(request, "No había cambios por guardar.")
        return redirect("monitoring:schedules")
    return render(request, "monitoring/schedule_form.html", {"category": category, "form": form})
