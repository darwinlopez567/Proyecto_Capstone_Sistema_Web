# Historial de versiones de reglas: consultar una versión, volver a ella o copiarla.

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.rules.repositories import RuleRepository
from apps.rules.services.factory import rule_service
from apps.rules.services.rules import RuleError
from core.models import Category

from .helpers import can_configure, can_view, rule_rows, user_can_configure


def _version(category_id, number):
    category = get_object_or_404(Category, pk=category_id)
    version = RuleRepository().version(category.pk, number)
    if version is None:
        raise Http404("No existe esa versión de reglas.")
    return category, version


@can_view
def version_detail(request, category_id, number):
    category, version = _version(category_id, number)
    if version.is_draft:
        return redirect("rules:draft", category_id=category.pk)
    review = rule_service().review(version)
    context = {
        "category": category,
        "version": version,
        "rules": rule_rows(RuleRepository().rules(version), review.broken),
        "review": review,
        "has_draft": RuleRepository().draft(category.pk) is not None,
        "can_configure": user_can_configure(request),
    }
    return render(request, "rules/version_detail.html", context)


@require_POST
@can_configure
def version_activate(request, category_id, number):
    category, version = _version(category_id, number)
    try:
        rule_service().activate(version, request.user)
    except RuleError as error:
        messages.error(request, str(error))
        return redirect("rules:version", category_id=category.pk, number=number)
    messages.success(request, f"La versión {number} de reglas vuelve a ser la vigente.")
    return redirect("rules:detail", category_id=category.pk)


@require_POST
@can_configure
def version_copy(request, category_id, number):
    category, version = _version(category_id, number)
    try:
        rule_service().draft_from(version, request.user)
    except RuleError as error:
        messages.error(request, str(error))
        return redirect("rules:version", category_id=category.pk, number=number)
    return redirect("rules:draft", category_id=category.pk)
