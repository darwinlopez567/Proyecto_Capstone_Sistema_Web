# Alta de usuarios en dos pasos: datos de acceso y luego permisos y alcance.

from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.users.forms import AccountForm, PermissionsForm, ScopeForm
from apps.users.services import NewUser
from apps.users.services.factory import registration_service
from core.decorators import module_permission_required
from core.module_permissions import role_defaults
from core.modules import Module
from core.permissions import Role

SESSION_KEY = "usuarios:nuevo"


@module_permission_required(Module.USERS)
def create_account(request):
    data = request.POST if request.method == "POST" else None
    form = AccountForm(data, initial=request.session.get(SESSION_KEY))
    if form.is_valid():
        request.session[SESSION_KEY] = form.cleaned_data
        return redirect("users:create_scope")
    return render(request, "users/create_account.html", {"form": form, "step": 1})


@module_permission_required(Module.USERS)
def create_scope(request):
    account = request.session.get(SESSION_KEY)
    if not account:
        return redirect("users:create")
    data = request.POST if request.method == "POST" else None
    form = ScopeForm(data, role=account["role"])
    permissions_form = PermissionsForm(data, permissions=role_defaults(account["role"]))
    if form.is_valid() and permissions_form.is_valid():
        scope = form.cleaned_data
        new_user = NewUser(
            **account,
            plants=scope["plants"],
            categories=scope["categories"],
            permissions=permissions_form.permissions(),
        )
        login_url = request.build_absolute_uri(reverse("access:login"))
        user, password = registration_service().register(new_user, request.user, login_url)
        del request.session[SESSION_KEY]
        messages.success(
            request,
            f"Se creó el usuario {user.email} y se le envió su contraseña temporal por correo ({password}).",
        )
        return redirect("users:index")
    context = {
        "form": form,
        "permissions_form": permissions_form,
        "account": account,
        "step": 2,
        "role_label": Role(account["role"]).label,
        "is_admin_role": account["role"] == Role.ADMIN,
    }
    return render(request, "users/create_scope.html", context)
