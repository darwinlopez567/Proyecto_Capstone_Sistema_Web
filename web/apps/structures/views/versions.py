# Historial de versiones de una estructura (HU-10): consultar una versión, ver
# qué cargas la usaron, volver a activarla o copiarla en un borrador.

from django.contrib import messages
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.structures.repositories import StructureRepository
from apps.structures.services.factory import structure_service
from apps.structures.services.structures import StructureError, compare_versions
from core.models import Category

from .structures import _can_configure, can_configure, can_view


def _version(category, number):
    version = StructureRepository().version(category.pk, number)
    if version is None or version.is_draft:
        raise Http404("La versión no existe.")
    return version


@can_view
def version_detail(request, category_id, number):
    category = get_object_or_404(Category, pk=category_id)
    version = _version(category, number)
    repository = StructureRepository()
    columns = list(repository.columns(version))
    previous = repository.previous_published(version)
    changes = compare_versions(list(repository.columns(previous)), columns) if previous else None
    loads, load_total = repository.loads(version)
    history = {item.pk: item for item in repository.history(category.pk)}
    context = {
        "category": category,
        "version": history.get(version.pk, version),
        "columns": columns,
        "previous": previous,
        "changes": changes,
        "loads": loads,
        "load_total": load_total,
        "draft": repository.draft(category.pk),
        "can_configure": _can_configure(request),
    }
    return render(request, "structures/version_detail.html", context)


@require_POST
@can_configure
def version_activate(request, category_id, number):
    category = get_object_or_404(Category, pk=category_id)
    version = _version(category, number)
    try:
        structure_service().activate(version, request.user)
    except StructureError as error:
        messages.error(request, str(error))
        return redirect("structures:version", category_id=category.pk, number=number)
    messages.success(request, f"La versión {number} vuelve a ser la vigente de {category.name}.")
    return redirect("structures:detail", category_id=category.pk)


@require_POST
@can_configure
def version_copy(request, category_id, number):
    category = get_object_or_404(Category, pk=category_id)
    version = _version(category, number)
    try:
        draft = structure_service().draft_from(version, request.user)
    except StructureError as error:
        messages.error(request, str(error))
        return redirect("structures:version", category_id=category.pk, number=number)
    messages.success(request, f"Se abrió el borrador {draft.number} con las columnas de la versión {number}.")
    return redirect("structures:draft", category_id=category.pk)


@require_POST
@can_configure
def structure_deactivate(request, category_id):
    category = get_object_or_404(Category, pk=category_id)
    try:
        version = structure_service().deactivate(category, request.user)
    except StructureError as error:
        messages.error(request, str(error))
    else:
        messages.info(
            request,
            f"Se desactivó la versión {version.number}. No se aceptarán cargas de {category.name} "
            "hasta activar una versión.",
        )
    return redirect("structures:detail", category_id=category.pk)
