from django.urls import path

from apps.access import views

app_name = "access"

urlpatterns = [
    path("ingresar/", views.login_view, name="login"),
    path("salir/", views.logout_view, name="logout"),
    path("cuenta-bloqueada/", views.locked, name="locked"),
    path("sesion/mantener/", views.keep_alive, name="keep_alive"),
    path("contrasena/cambiar/", views.password_change, name="password_change"),
    path("recuperar/", views.request_code, name="password_reset"),
    path("recuperar/codigo/", views.verify_code, name="password_reset_code"),
    path("recuperar/reenviar/", views.resend_code, name="password_reset_resend"),
    path("recuperar/nueva/", views.new_password, name="password_reset_new"),
]
