# Registro técnico de usuarios en el panel de Django (la pantalla propia es de RF-02).

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.contrib.auth.forms import BaseUserCreationForm

from apps.users.models import User


class UserCreationForm(BaseUserCreationForm):
    class Meta:
        model = User
        fields = ("email", "first_name", "last_name", "role", "plant_id")


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    add_form = UserCreationForm
    list_display = ("email", "full_name", "role", "is_active", "is_locked", "last_login")
    list_filter = ("role", "is_active")
    search_fields = ("email", "first_name", "last_name")
    ordering = ("email",)
    readonly_fields = ("last_login", "date_joined", "password_changed_at")
    fieldsets = (
        (None, {"fields": ("email", "password")}),
        ("Datos personales", {"fields": ("first_name", "last_name", "role", "plant_id")}),
        (
            "Seguridad",
            {"fields": ("is_active", "must_change_password", "failed_login_attempts", "locked_at")},
        ),
        ("Panel técnico", {"fields": ("is_staff", "is_superuser")}),
        ("Fechas", {"fields": ("last_login", "date_joined", "password_changed_at")}),
    )
    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "first_name", "last_name", "role", "plant_id", "password1", "password2"),
            },
        ),
    )

    @admin.display(boolean=True, description="bloqueado")
    def is_locked(self, obj):
        return obj.is_locked
