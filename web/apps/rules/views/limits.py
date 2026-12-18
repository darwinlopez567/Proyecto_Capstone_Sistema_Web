# Tabla de límites por análisis y producto de una categoría.

from django.contrib import messages
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.rules.forms import LimitForm
from apps.rules.models import Limit
from apps.rules.repositories import LimitRepository
from apps.rules.services.factory import limit_service
from apps.rules.services.limits import LimitError
from core.models import Category

from .helpers import can_configure, can_view, user_can_configure


@can_view
def limit_list(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    repository = LimitRepository()
    analyses = list(repository.analyses(category.pk))
    limits = list(repository.limits(category.pk))
    for analysis in analyses:
        analysis.limit_rows = [x for x in limits if x.analysis_id == analysis.pk]
    context = {
        "category": category,
        "analyses": analyses,
        "limit_count": len(limits),
        "without": sum(1 for a in analyses if a.is_active and not a.limit_rows),
        "can_configure": user_can_configure(request),
    }
    return render(request, "rules/limits.html", context)


def _initial(limit: Limit | None, request) -> dict:
    if limit is None:
        return {"analysis": request.GET.get("analisis"), "kind": "numero"}
    return {
        "analysis": limit.analysis_id,
        "product": limit.product_id,
        "kind": "texto" if limit.text else "numero",
        "minimum": limit.minimum,
        "maximum": limit.maximum,
        "text": limit.text,
        "unit": limit.unit,
        "valid_from": limit.valid_from,
        "valid_to": limit.valid_to,
    }


def _limit_form(request, category, limit=None):
    repository = LimitRepository()
    data = request.POST if request.method == "POST" else None
    form = LimitForm(
        data,
        initial=_initial(limit, request),
        analyses=repository.analyses(category.pk).filter(is_active=True),
        products=repository.products(),
    )
    if form.is_valid():
        try:
            limit_service().save(limit, request.user, **form.limit_fields())
        except LimitError as error:
            form.add_error(None, str(error))
        else:
            messages.success(request, "Se guardó el límite.")
            return redirect("rules:limits", category_id=category.pk)
    return render(request, "rules/limit_form.html", {"category": category, "form": form, "limit": limit})


@can_configure
def limit_create(request, category_id):
    return _limit_form(request, get_object_or_404(Category, pk=category_id))


@can_configure
def limit_edit(request, pk):
    limit = get_object_or_404(Limit.objects.select_related("analysis__category"), pk=pk)
    return _limit_form(request, limit.analysis.category, limit)


@require_POST
@can_configure
def limit_delete(request, pk):
    limit = get_object_or_404(Limit.objects.select_related("analysis"), pk=pk)
    category_id = limit.analysis.category_id
    limit_service().delete(limit, request.user)
    messages.success(request, "Se eliminó el límite.")
    return redirect("rules:limits", category_id=category_id)
