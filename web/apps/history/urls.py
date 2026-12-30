from django.urls import path

from apps.history import views

app_name = "history"

urlpatterns = [
    path("", views.load_list, name="index"),
    path("combinado/", views.combined, name="combined"),
    path("<int:load_id>/original/", views.download_original, name="download"),
]
