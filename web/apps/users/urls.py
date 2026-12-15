from django.urls import path

from apps.users import views

app_name = "users"

urlpatterns = [
    path("", views.user_list, name="index"),
    path("nuevo/", views.create_account, name="create"),
    path("nuevo/alcance/", views.create_scope, name="create_scope"),
    path("<int:pk>/editar/", views.user_edit, name="edit"),
    path("<int:pk>/permisos/", views.user_permissions, name="permissions"),
    path("<int:pk>/estado/", views.user_set_active, name="set_active"),
    path("<int:pk>/desbloquear/", views.user_unlock, name="unlock"),
    path("<int:pk>/contrasena-temporal/", views.user_resend_password, name="resend_password"),
    path("solicitudes/<int:pk>/rechazar/", views.unlock_reject, name="unlock_reject"),
]
