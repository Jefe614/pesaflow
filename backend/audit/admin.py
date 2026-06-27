"""
Audit admin — read-only view of the audit log.
"""

from django.contrib import admin

from audit.models import AuditLog


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    """Read-only admin for the immutable audit log."""

    list_display = ["created_at", "action", "content_type", "object_id", "user", "description"]
    list_filter = ["action", "content_type", "created_at"]
    search_fields = ["object_id", "user__phone_number", "description"]
    readonly_fields = [f.name for f in AuditLog._meta.fields]
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False