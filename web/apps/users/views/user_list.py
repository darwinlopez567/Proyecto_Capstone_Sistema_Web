# Lista de usuarios con su estado y las solicitudes de desbloqueo pendientes.

from django.core.paginator import Paginator
from django.shortcuts import render

from apps.users.forms import UserFilterForm
from apps.users.repositories import UserRepository
from core.decorators import module_permission_required
from core.modules import Module
from core.repositories import CatalogRepository

PAGE_SIZE = 20


@module_permission_required(Module.USERS)
def user_list(request):
    users = UserRepository()
    form = UserFilterForm(request.GET or None)
    page = Paginator(users.search(**form.criteria()), PAGE_SIZE).get_page(request.GET.get("pagina"))
    plant_names = CatalogRepository().plant_names()
    for user in page.object_list:
        user.plant_name = plant_names.get(user.plant_id)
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
