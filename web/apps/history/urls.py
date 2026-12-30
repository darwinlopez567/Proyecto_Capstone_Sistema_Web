from django.urls import path

from apps.history import views

app_name = "history"

urlpatterns = [
    path("", views.load_list, name="index"),
    path("combinado/", views.combined, name="combined"),
    path("reaperturas/", views.reopening_list, name="reopenings"),
    path("reaperturas/nueva/", views.reopening_create, name="reopening_create"),
    path("reaperturas/<int:request_id>/cancelar/", views.reopening_cancel, name="reopening_cancel"),
    path("<int:load_id>/original/", views.download_original, name="download"),
]
