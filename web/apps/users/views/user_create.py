# Alta de usuarios en dos pasos: datos de acceso y luego alcance de datos.

from django.contrib import messages
from django.shortcuts import redirect, render
from django.urls import reverse

from apps.users.forms import AccountForm, ScopeForm
from apps.users.services import NewUser
from apps.users.services.factory import registration_service
from core.decorators import role_required
from core.permissions import Role

SESSION_KEY = "usuarios:nuevo"


@role_required(Role.ADMIN)
def create_account(request):
    data = request.POST if request.method == "POST" else None
    form = AccountForm(data, initial=request.session.get(SESSION_KEY))
    if form.is_valid():
        request.session[SESSION_KEY] = form.cleaned_data
        return redirect("users:create_scope")
    return render(request, "users/create_account.html", {"form": form, "step": 1})


@role_required(Role.ADMIN)
def create_scope(request):
    account = request.session.get(SESSION_KEY)
    if not account:
        return redirect("users:create")
    form = ScopeForm(request.POST if request.method == "POST" else None, role=account["role"])
    if form.is_valid():
        data = NewUser(
            **account, plant=form.cleaned_data["plant"], categories=form.cleaned_data["categories"]
        )
        login_url = request.build_absolute_uri(reverse("access:login"))
        user, password = registration_service().register(data, request.user, login_url)
        del request.session[SESSION_KEY]
        messages.success(
            request,
            f"Se creó el usuario {user.email} y se le envió su contraseña temporal por correo ({password}).",
        )
        return redirect("users:index")
    context = {"form": form, "account": account, "step": 2, "role_label": Role(account["role"]).label}
    return render(request, "users/create_scope.html", context)
