# Recuperación de contraseña en tres pasos: correo, código y nueva contraseña.
# El avance entre pasos se guarda en la sesión.

import time

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import login_not_required
from django.shortcuts import redirect, render
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST

from apps.access.forms import ResetCodeForm, ResetRequestForm, SetPasswordForm
from apps.access.services.factory import password_reset_service
from apps.access.services.password_reset import CodeStatus

EMAIL_KEY = "reset_email"
USER_KEY = "reset_user_id"
VERIFIED_KEY = "reset_verified_at"

CODE_ERRORS = {
    CodeStatus.EXPIRED: "El código venció. Solicite uno nuevo.",
    CodeStatus.TOO_MANY_ATTEMPTS: "Superó los intentos permitidos para este código. Solicite uno nuevo.",
}


def mask_email(email: str) -> str:
    name, _, domain = email.partition("@")
    hidden = name[0] + "•••" + (name[-1] if len(name) > 1 else "")
    return f"{hidden}@{domain}"


@login_not_required
@never_cache
def request_code(request):
    form = ResetRequestForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        email = form.cleaned_data["email"].lower()
        password_reset_service().request_code(email)
        request.session[EMAIL_KEY] = email
        request.session.pop(USER_KEY, None)
        return redirect("access:password_reset_code")
    return render(request, "access/password_reset_request.html", {"form": form})


@login_not_required
@never_cache
def verify_code(request):
    email = request.session.get(EMAIL_KEY)
    if not email:
        return redirect("access:password_reset")
    service = password_reset_service()
    form = ResetCodeForm(request.POST or None)
    error = None
    if request.method == "POST" and form.is_valid():
        check = service.verify_code(email, form.cleaned_data["code"])
        if check.status is CodeStatus.VALID:
            request.session[USER_KEY] = check.user.pk
            request.session[VERIFIED_KEY] = int(time.time())
            return redirect("access:password_reset_new")
        error = CODE_ERRORS.get(check.status, "El código no es correcto.")
        if check.remaining_attempts:
            left = check.remaining_attempts
            error += f" Le queda {left} intento." if left == 1 else f" Le quedan {left} intentos."
    context = {
        "form": form,
        "error": error,
        "masked_email": mask_email(email),
        "minutes": service.minutes_valid(),
        "wait_seconds": service.seconds_to_resend(email),
    }
    return render(request, "access/password_reset_code.html", context)


@login_not_required
@require_POST
def resend_code(request):
    email = request.session.get(EMAIL_KEY)
    if not email:
        return redirect("access:password_reset")
    service = password_reset_service()
    if service.seconds_to_resend(email) == 0:
        service.request_code(email)
        messages.success(request, "Le enviamos un nuevo código.")
    return redirect("access:password_reset_code")


@login_not_required
@never_cache
def new_password(request):
    user = _verified_user(request)
    if user is None:
        messages.info(request, "Valide el código enviado a su correo para continuar.")
        return redirect("access:password_reset")
    form = SetPasswordForm(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        password_reset_service().reset_password(user, form.cleaned_data["new_password"])
        for key in (EMAIL_KEY, USER_KEY, VERIFIED_KEY):
            request.session.pop(key, None)
        if user.is_locked:
            messages.info(request, "Su contraseña se actualizó, pero la cuenta sigue bloqueada.")
        else:
            messages.success(request, "Su contraseña se actualizó. Ya puede ingresar.")
        return redirect("access:login")
    return render(request, "access/password_reset_new.html", {"form": form})


def _verified_user(request):
    user_id = request.session.get(USER_KEY)
    verified_at = request.session.get(VERIFIED_KEY, 0)
    limit = password_reset_service().minutes_valid() * 60
    if not user_id or time.time() - verified_at > limit:
        return None
    return get_user_model().objects.filter(pk=user_id, is_active=True).first()
