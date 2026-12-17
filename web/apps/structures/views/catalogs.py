# Administración de plantas, negocios, categorías y líneas (HU-41).

from django.contrib import messages
from django.core.paginator import Paginator
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.structures.catalog_types import CATALOGS, get_catalog
from apps.structures.forms import CatalogFilterForm, form_class
from apps.structures.repositories import CatalogAdminRepository
from apps.structures.services.factory import catalog_service
from core.decorators import module_permission_required
from core.module_permissions import Action
from core.modules import Module

PAGE_SIZE = 20

can_view = module_permission_required(Module.STRUCTURES)
can_configure = module_permission_required(Module.STRUCTURES, Action.CONFIGURE)


def _catalog(kind):
    catalog = get_catalog(kind)
    if catalog is None:
        raise Http404
    return catalog


def _summary(catalog, repository) -> dict:
    if catalog.slug == "plantas":
        return repository.plant_summary()
    if catalog.slug == "categorias":
        return repository.category_summary()
    return {}


@can_view
def catalog_list(request, kind="plantas"):
    catalog = _catalog(kind)
    repository = CatalogAdminRepository()
    form = CatalogFilterForm(request.GET or None)
    items = repository.search(catalog.model, **form.criteria())
    page = Paginator(items, PAGE_SIZE).get_page(request.GET.get("pagina"))
    summary = _summary(catalog, repository)
    for item in page.object_list:
        item.summary = summary.get(item.pk, {})
    query = request.GET.copy()
    query.pop("pagina", None)
    context = {
        "catalog": catalog,
        "catalogs": CATALOGS.values(),
        "form": form,
        "page": page,
        "query": query.urlencode(),
        "stats": repository.stats(catalog.model),
        "can_configure": request.user.has_module_permission(Module.STRUCTURES, Action.CONFIGURE),
    }
    return render(request, "structures/catalogs/index.html", context)


def _initial(catalog, item, repository) -> dict:
    if item is None:
        return {}
    initial = {"name": item.name}
    if catalog.slug == "plantas":
        initial["categories"] = repository.plant_category_ids(item)
    if catalog.slug == "categorias":
        initial |= {"kind": item.kind, "frequency": item.frequency, "deadline_day": item.deadline_day}
    return initial


def _edit(request, catalog, item=None):
    repository = CatalogAdminRepository()
    data = request.POST if request.method == "POST" else None
    form = form_class(catalog)(data, catalog=catalog, item=item, initial=_initial(catalog, item, repository))
    if form.is_valid():
        saved = catalog_service().save(catalog, item, form.values(), request.user)
        verb = "actualizó" if item else "creó"
        messages.success(request, f"Se {verb} {catalog.article} {catalog.singular} {saved.name}.")
        return redirect("structures:catalogs", kind=catalog.slug)
    return render(request, "structures/catalogs/form.html", {"catalog": catalog, "item": item, "form": form})


@can_configure
def catalog_create(request, kind):
    return _edit(request, _catalog(kind))


@can_configure
def catalog_edit(request, kind, pk):
    catalog = _catalog(kind)
    return _edit(request, catalog, get_object_or_404(catalog.model, pk=pk))


@require_POST
@can_configure
def catalog_set_active(request, kind, pk):
    catalog = _catalog(kind)
    item = get_object_or_404(catalog.model, pk=pk)
    active = request.POST.get("active") == "1"
    service = catalog_service()
    if not active and request.POST.get("confirmed") != "1":
        warnings = service.usage_warnings(item)
        if warnings:
            context = {"catalog": catalog, "item": item, "warnings": warnings}
            return render(request, "structures/catalogs/deactivate.html", context)
    service.set_active(catalog, item, active, request.user)
    state = "activó" if active else "desactivó"
    messages.success(request, f"Se {state} {catalog.article} {catalog.singular} {item.name}.")
    return redirect("structures:catalogs", kind=catalog.slug)
