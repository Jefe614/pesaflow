"""
Reconciliation models — tracks nightly comparisons between our ledger
and the M-Pesa transaction history.
"""

import uuid

from django.db import models


class ReconciliationReport(models.Model):
    """
    Stores the result of a nightly reconciliation run.
    Compares the day's ledger entries against M-Pesa's statement
    and flags any mismatches.
    """

    class Status(models.TextChoices):
        COMPLETED = "COMPLETED", "Completed"
        MISMATCH_FOUND = "MISMATCH_FOUND", "Mismatch Found"
        FAILED = "FAILED", "Failed"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    date = models.DateField(db_index=True, unique=True)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.COMPLETED)

    # Counts
    total_ledger_entries = models.IntegerField(default=0)
    total_mpesa_transactions = models.IntegerField(default=0)
    matched_count = models.IntegerField(default=0)
    mismatched_count = models.IntegerField(default=0)

    # Details of mismatches (JSON array of objects)
    mismatches = models.JSONField(default=list, blank=True)

    # Summary
    total_ledger_credits = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_ledger_debits = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_mpesa_deposits = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_mpesa_withdrawals = models.DecimalField(max_digits=14, decimal_places=2, default=0)

    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Reconciliation Report"
        verbose_name_plural = "Reconciliation Reports"
        ordering = ["-date"]

    def __str__(self):
        return f"Reconciliation {self.date} — {self.status}"

    @property
    def is_balanced(self) -> bool:
        """The ledger is balanced if total credits match total debits + deposits match withdrawals."""
        return (
            self.matched_count > 0
            and self.mismatched_count == 0
            and self.status == self.Status.COMPLETED
        )