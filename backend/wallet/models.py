"""
Wallet models — double-entry accounting system.
Balance is NEVER stored; it is always derived from ledger entries.
"""

import uuid

from django.conf import settings
from django.db import models


class Wallet(models.Model):
    """
    A user's digital wallet.
    Balance is computed as SUM(credit entries) - SUM(debit entries).
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="wallet",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Wallet"
        verbose_name_plural = "Wallets"

    def __str__(self):
        return f"Wallet({self.user.phone_number})"

    @property
    def balance(self):
        """Derived balance: total credits - total debits."""
        credits = self.entries.filter(
            entry_type=LedgerEntry.EntryType.CREDIT
        ).aggregate(total=models.Sum("amount"))["total"] or 0
        debits = self.entries.filter(
            entry_type=LedgerEntry.EntryType.DEBIT
        ).aggregate(total=models.Sum("amount"))["total"] or 0
        return credits - debits


class LedgerEntry(models.Model):
    """
    An atomic ledger entry representing money movement.
    Every transfer creates TWO entries: a DEBIT on sender + a CREDIT on recipient.
    This table is append-only — entries are never updated or deleted.
    """

    class EntryType(models.TextChoices):
        CREDIT = "CREDIT", "Credit"
        DEBIT = "DEBIT", "Debit"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    wallet = models.ForeignKey(
        Wallet, on_delete=models.CASCADE, related_name="entries"
    )
    entry_type = models.CharField(max_length=6, choices=EntryType.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    description = models.CharField(max_length=255, blank=True)
    # Link back to an external transaction ID (set later by payments app)
    # This avoids a hard dependency on the payments.Transaction model
    transaction_id = models.CharField(max_length=255, null=True, blank=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Ledger Entry"
        verbose_name_plural = "Ledger Entries"
        ordering = ["-created_at"]
        # Ensure no negative balance at DB level
        constraints = [
            models.CheckConstraint(
                check=models.Q(amount__gte=0),
                name="ledger_entry_amount_non_negative",
            )
        ]

    def __str__(self):
        return f"{self.entry_type} {self.amount} — {self.wallet}"