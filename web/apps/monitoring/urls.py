from django.urls import path

from apps.monitoring import views

app_name = "monitoring"

urlpatterns = [
    path("calendario/", views.schedule_list, name="schedules"),
    path("calendario/<int:category_id>/", views.schedule_edit, name="schedule_edit"),
]
