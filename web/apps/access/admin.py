from django.contrib import admin

from apps.access.models import UnlockRequest


@admin.register(UnlockRequest)
class UnlockRequestAdmin(admin.ModelAdmin):
    list_display = ("user", "status", "created_at", "resolved_at", "resolved_by")
    list_filter = ("status",)
    search_fields = ("user__email",)
    readonly_fields = ("user", "reason", "created_at", "resolved_at", "resolved_by")
