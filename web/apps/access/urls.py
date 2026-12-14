from django.urls import path

from apps.access import views

app_name = "access"

urlpatterns = [
    path("ingresar/", views.login_view, name="login"),
    path("salir/", views.logout_view, name="logout"),
    path("sesion/mantener/", views.keep_alive, name="keep_alive"),
    path("contrasena/cambiar/", views.password_change, name="password_change"),
]
