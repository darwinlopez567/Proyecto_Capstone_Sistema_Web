from django.urls import path

from apps.audit import views

app_name = "audit"

urlpatterns = [
    path("", views.log_list, name="index"),
    path("informe/", views.log_report, name="report"),
    path("<int:pk>/revertir/", views.revert_entry, name="revert"),
]
