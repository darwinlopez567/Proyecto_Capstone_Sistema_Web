from django.urls import path

from apps.history import views

app_name = "history"

urlpatterns = [
    path("", views.load_list, name="index"),
    path("<int:load_id>/original/", views.download_original, name="download"),
]
