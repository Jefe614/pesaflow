"""
Reconciliation admin — view nightly reports in Django admin.
"""

from django.contrib import admin

from reconciliation.models import ReconciliationReport


@admin.register(ReconciliationReport)
class ReconciliationReportAdmin(admin.ModelAdmin):
    """Admin view for reconciliation reports."""

    list_display = [
        "date", "status", "total_ledger_entries", "total_mpesa_transactions",
        "matched_count", "mismatched_count", "is_balanced",
    ]
    list_filter = ["status", "date"]
    search_fields = ["date"]
    date_hierarchy = "date"
    readonly_fields = [f.name for f in ReconciliationReport._meta.fields]
    ordering = ["-date"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False