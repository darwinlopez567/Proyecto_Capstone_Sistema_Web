# Edición de los datos de un usuario y acciones sobre su cuenta.

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_POST

from apps.access.models import UnlockRequest
from apps.users.forms import AccountForm
from apps.users.services.account_admin import AccountActionError
from apps.users.services.factory import account_admin_service
from core.decorators import module_permission_required
from core.module_permissions import Action
from core.modules import Module

can_configure = module_permission_required(Module.USERS, Action.CONFIGURE)


def _target(pk):
    return get_object_or_404(get_user_model(), pk=pk)


def _login_url(request) -> str:
    return request.build_absolute_uri(reverse("access:login"))


def _back(request, user):
    target = request.POST.get("next", "")
    if not url_has_allowed_host_and_scheme(target, {request.get_host()}):
        target = reverse("users:edit", args=[user.pk])
    return redirect(target)


@can_configure
def user_edit(request, pk):
    user = _target(pk)
    data = request.POST if request.method == "POST" else None
    initial = {k: getattr(user, k) for k in ("first_name", "last_name", "email", "role")}
    form = AccountForm(data, initial=initial, user_id=user.pk)
    if form.is_valid():
        try:
            needs_plant = account_admin_service().update(user, request.user, **form.cleaned_data)
        except AccountActionError as error:
            form.add_error("role", str(error))
        else:
            if needs_plant:
                messages.warning(
                    request, "El nuevo rol trabaja con plantas asignadas: elíjalas para terminar."
                )
                return redirect("users:permissions", pk=user.pk)
            messages.success(request, f"Se guardaron los datos de {user.email}.")
            return redirect("users:index")
    return render(request, "users/edit.html", {"form": form, "target": user})


@require_POST
@can_configure
def user_set_active(request, pk):
    user = _target(pk)
    active = request.POST.get("active") == "1"
    try:
        account_admin_service().set_active(user, request.user, active)
    except AccountActionError as error:
        messages.error(request, str(error))
    else:
        state = "activó" if active else "desactivó"
        messages.success(request, f"Se {state} la cuenta de {user.email}.")
    return _back(request, user)


@require_POST
@can_configure
def user_unlock(request, pk):
    user = _target(pk)
    password = account_admin_service().unlock(user, request.user, _login_url(request))
    messages.success(
        request,
        f"Se desbloqueó la cuenta de {user.email} y se le envió una contraseña temporal ({password}).",
    )
    return _back(request, user)


@require_POST
@can_configure
def user_resend_password(request, pk):
    user = _target(pk)
    try:
        password = account_admin_service().resend_password(user, request.user, _login_url(request))
    except AccountActionError as error:
        messages.error(request, str(error))
    else:
        messages.success(request, f"Se envió una nueva contraseña temporal a {user.email} ({password}).")
    return _back(request, user)


@require_POST
@can_configure
def unlock_reject(request, pk):
    unlock_request = get_object_or_404(UnlockRequest, pk=pk, status=UnlockRequest.Status.PENDING)
    account_admin_service().reject_unlock(unlock_request, request.user)
    messages.info(
        request, f"Se rechazó la solicitud de {unlock_request.user.email}; la cuenta sigue bloqueada."
    )
    return redirect("users:index")
