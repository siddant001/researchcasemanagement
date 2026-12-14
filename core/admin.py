"""Read-only Django admin view of the audit log."""
from django.contrib import admin

from .models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "action", "target_type", "target_id", "ip_address")
    list_filter = ("action",)
    search_fields = ("user__username", "target_id", "detail")
    readonly_fields = [f.name for f in AuditLog._meta.get_fields() if getattr(f, "editable", True)]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
