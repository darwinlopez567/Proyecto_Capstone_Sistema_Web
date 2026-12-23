from django.urls import path

from apps.uploads import views

app_name = "uploads"

urlpatterns = [
    path("", views.upload_list, name="index"),
    path("nueva/", views.upload_create, name="create"),
    path("pendientes/<int:file_id>/", views.upload_pending, name="pending"),
    path("pendientes/<int:file_id>/verificacion/", views.upload_verification, name="verification"),
    path("pendientes/<int:file_id>/descartar/", views.upload_discard, name="discard"),
]
