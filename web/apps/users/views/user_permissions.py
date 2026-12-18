# Edición del alcance de datos y de los permisos por módulo de un usuario.

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404, redirect, render

from apps.users.forms import PermissionsForm, ScopeForm
from apps.users.services.factory import permission_service
from core.decorators import module_permission_required
from core.module_permissions import Action
from core.modules import Module
from core.permissions import Role


@module_permission_required(Module.USERS, Action.CONFIGURE)
def user_permissions(request, pk):
    user = get_object_or_404(get_user_model(), pk=pk)
    data = request.POST if request.method == "POST" else None
    initial = {
        "plants": list(user.plants.values_list("pk", flat=True)),
        "categories": list(user.categories.values_list("pk", flat=True)),
    }
    form = ScopeForm(data, role=user.role, initial=initial)
    permissions_form = PermissionsForm(data, permissions=user.permissions_by_module())
    if form.is_valid() and permissions_form.is_valid():
        scope = form.cleaned_data
        changed = permission_service().update(
            user, request.user, scope["plants"], scope["categories"], permissions_form.permissions()
        )
        if changed:
            messages.success(request, f"Se guardaron los permisos de {user.email}.")
        else:
            messages.info(request, "No hubo cambios en los permisos.")
        return redirect("users:index")
    context = {
        "form": form,
        "permissions_form": permissions_form,
        "target": user,
        "role_label": user.get_role_display(),
        "is_admin_role": user.role == Role.ADMIN,
    }
    return render(request, "users/permissions.html", context)
