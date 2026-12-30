from django.urls import path

from apps.history import views

app_name = "history"

urlpatterns = [
    path("", views.load_list, name="index"),
    path("combinado/", views.combined, name="combined"),
    path("reproceso/", views.reprocess_list, name="reprocesses"),
    path("reproceso/<int:reprocess_id>/", views.reprocess_detail, name="reprocess"),
    path("reproceso/<int:reprocess_id>/avance/", views.reprocess_status, name="reprocess_status"),
    path("reproceso/<int:reprocess_id>/aplicar/", views.reprocess_apply, name="reprocess_apply"),
    path("reproceso/<int:reprocess_id>/descartar/", views.reprocess_discard, name="reprocess_discard"),
    path("reproceso/<int:reprocess_id>/filas/", views.reprocess_download, name="reprocess_download"),
    path("<int:load_id>/original/", views.download_original, name="download"),
]
