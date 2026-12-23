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
    path("pendientes/<int:file_id>/descartar/", views.upload_discard, name="discard"),
]
