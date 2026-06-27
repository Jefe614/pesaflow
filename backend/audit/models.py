"""
Audit models — immutable, append-only audit log.
Every state change across Wallet, Transaction, and LedgerEntry is recorded here.
A PostgreSQL trigger at the DB level enforces that no row can be updated or deleted.
"""

import uuid

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models


class AuditLog(models.Model):
    """
    Append-only audit trail.
    Every write to Wallet, Transaction, and LedgerEntry appends a row here.
    PostgreSQL trigger prohibits UPDATE/DELETE on this table.
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    # The user who performed the action (null for system actions)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="audit_logs",
    )

    # Generic foreign key to the affected object
    content_type = models.ForeignKey(ContentType, on_delete=models.CASCADE)
    object_id = models.CharField(max_length=255)
    content_object = GenericForeignKey("content_type", "object_id")

    # What happened
    action = models.CharField(
        max_length=20,
        choices=[
            ("CREATE", "Create"),
            ("UPDATE", "Update"),
            ("DELETE", "Delete"),
            ("STATUS_CHANGE", "Status Change"),
        ],
    )

    # Snapshot of the changed fields (before/after)
    changes = models.JSONField(default=dict, blank=True)

    # Human-readable description
    description = models.CharField(max_length=500, blank=True)

    # IP address of the requester
    ip_address = models.GenericIPAddressField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        verbose_name = "Audit Log"
        verbose_name_plural = "Audit Logs"
        ordering = ["-created_at"]
        # No constraints that prevent appending — but PG trigger enforces read-only

    def __str__(self):
        return f"{self.action} on {self.content_type} ({self.object_id})"

    def save(self, *args, **kwargs):
        """Prevent updates — only INSERT is allowed."""
        if self._state.adding is False:
            raise RuntimeError("AuditLog is append-only; updates are prohibited by database trigger.")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise RuntimeError("AuditLog is append-only; deletes are prohibited by database trigger.")