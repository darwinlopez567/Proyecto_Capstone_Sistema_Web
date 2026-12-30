# Semáforo de entregas y el historial de cada celda (HU-27).

from django.http import Http404
from django.shortcuts import render
from django.utils import timezone

from apps.history.services.factory import reopening_service
from apps.monitoring.forms import BoardFilterForm
from apps.monitoring.services import CellStatus
from apps.monitoring.services.factory import board_service
from apps.uploads.services import upload_scope
from core.decorators import module_permission_required
from core.models import Category
from core.module_permissions import Action
from core.modules import Module
from core.permissions import Role


@module_permission_required(Module.MONITORING)
def board(request):
    today = timezone.localdate()
    scope = upload_scope(request.user)
    form = BoardFilterForm(request.GET, plants=scope.plants, today=today)
    result = board_service().build(request.user, scope, form.chosen_plants, form.week_period, today)
    rows = result.rows
    if form.chosen_status:
        rows = [row for row in rows if row.has(form.chosen_status)]
    context = {
        "form": form,
        "board": result,
        "rows": rows,
        "legend": list(CellStatus),
        "can_configure": request.user.has_module_permission(Module.MONITORING, Action.CONFIGURE),
    }
    return render(request, "monitoring/board.html", context)


@module_permission_required(Module.MONITORING)
def delivery_detail(request, plant_id: int, category_id: int):
    scope = upload_scope(request.user)
    plant = next((item for item in scope.plants if item.pk == plant_id), None)
    category = next((item for item in scope.categories if item.pk == category_id), None)
    if plant is None or category is None:
        raise Http404
    service = board_service()
    rule = service.rule(plant, category)
    if rule is None:
        raise Http404
    user = request.user
    can_reopen = user.role != Role.ADMIN and user.has_module_permission(Module.REOPENINGS, Action.EXECUTE)
    context = {
        "plant": plant,
        "category": category,
        "rule": rule,
        "history": service.history(plant, category, rule, timezone.localdate()),
        "can_declare": rule.frequency != Category.Frequency.EVENTUAL,
        "can_execute": request.user.has_module_permission(Module.UPLOADS, Action.EXECUTE),
        "can_reopen": can_reopen,
        "requested": reopening_service().requests.pending_starts(plant.pk, category.pk),
    }
    return render(request, "monitoring/detail.html", context)
