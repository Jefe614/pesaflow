"""
Payment transaction model — tracks the lifecycle of every M-Pesa interaction.
"""

import uuid

from django.conf import settings
from django.db import models


class Transaction(models.Model):
    """
    Represents a single payment operation (deposit or withdrawal).
    Tracks the full lifecycle: PENDING → CONFIRMED/FAILED.
    """

    class Type(models.TextChoices):
        DEPOSIT = "DEPOSIT", "Deposit (STK Push)"
        WITHDRAWAL = "WITHDRAWAL", "Withdrawal (B2C)"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        CONFIRMED = "CONFIRMED", "Confirmed"
        FAILED = "FAILED", "Failed"
        HELD = "HELD", "Held (funds locked while processing)"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="transactions",
    )
    transaction_type = models.CharField(max_length=11, choices=Type.choices)
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    status = models.CharField(
        max_length=9, choices=Status.choices, default=Status.PENDING
    )
    # M-Pesa reference
    mpesa_receipt = models.CharField(max_length=50, null=True, blank=True, db_index=True)
    mpesa_result_code = models.CharField(max_length=10, null=True, blank=True)
    mpesa_result_desc = models.TextField(blank=True)

    # Idempotency
    idempotency_key = models.CharField(
        max_length=255, null=True, blank=True, unique=True, db_index=True
    )

    # Callback payload (raw)
    callback_payload = models.JSONField(default=dict, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "Transaction"
        verbose_name_plural = "Transactions"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.transaction_type} {self.amount} [{self.status}]"