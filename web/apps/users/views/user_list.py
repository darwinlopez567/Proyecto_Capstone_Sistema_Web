# Lista de usuarios con su estado y las solicitudes de desbloqueo pendientes.

from django.core.paginator import Paginator
from django.shortcuts import render

from apps.users.forms import UserFilterForm
from apps.users.repositories import UserRepository
from core.decorators import module_permission_required
from core.modules import Module

PAGE_SIZE = 20


@module_permission_required(Module.USERS)
def user_list(request):
    users = UserRepository()
    form = UserFilterForm(request.GET or None)
    found = users.search(**form.criteria()).prefetch_related("plants")
    page = Paginator(found, PAGE_SIZE).get_page(request.GET.get("pagina"))
    for user in page.object_list:
        user.plant_label = ", ".join(sorted(p.name for p in user.plants.all()))
    query = request.GET.copy()
    query.pop("pagina", None)
    context = {
        "form": form,
        "page": page,
        "query": query.urlencode(),
        "stats": users.stats(),
        "unlock_requests": users.pending_unlock_requests(),
    }
    return render(request, "users/index.html", context)
