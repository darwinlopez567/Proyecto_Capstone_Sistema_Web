from django.urls import path

from apps.uploads import views

app_name = "uploads"

urlpatterns = [
    path("", views.upload_list, name="index"),
    path("nueva/", views.upload_create, name="create"),
    path("pendientes/<int:file_id>/", views.upload_pending, name="pending"),
    path("pendientes/<int:file_id>/verificacion/", views.upload_verification, name="verification"),
    path("pendientes/<int:file_id>/ejecutar/", views.upload_execute, name="execute"),
    path("ejecuciones/<int:file_id>/", views.execution_detail, name="execution"),
    path("ejecuciones/<int:file_id>/estado/", views.execution_status, name="execution_status"),
    path("ejecuciones/<int:file_id>/reintentar/", views.execution_retry, name="retry"),
    path("sin-datos/", views.no_data_list, name="no_data"),
    path("sin-datos/nuevo/", views.no_data_create, name="no_data_create"),
    path("sin-datos/<int:period_id>/anular/", views.no_data_cancel, name="no_data_cancel"),
    path("errores/", views.error_list, name="errors"),
    path("errores/<int:load_id>/", views.error_detail, name="error_detail"),
    path("errores/<int:load_id>/descargar/", views.error_download, name="error_download"),
    path("pendientes/<int:file_id>/descartar/", views.upload_discard, name="discard"),
]
