# Cambio de contraseña: obligatorio en el primer ingreso y voluntario después.

from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache

from apps.access.forms import ChangePasswordForm, SetPasswordForm
from apps.access.services.factory import password_service


@never_cache
def password_change(request):
    user = request.user
    first_login = user.must_change_password
    form_class = SetPasswordForm if first_login else ChangePasswordForm
    form = form_class(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        password_service().change(user, form.cleaned_data["new_password"])
        update_session_auth_hash(request, user)
        messages.success(request, "Su contraseña se guardó correctamente.")
        return redirect("home")
    template = "access/password_first_login.html" if first_login else "access/password_change.html"
    return render(request, template, {"form": form})
