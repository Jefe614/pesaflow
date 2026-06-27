"""
Celery tasks for payment processing.
Handles timeout recovery for PENDING transactions and resolves stuck payments.
"""

import logging
from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from payments.daraja import DarajaClient
from payments.models import Transaction
from wallet.models import LedgerEntry, Wallet

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def resolve_pending_transactions(self):
    """
    Find PENDING transactions older than 2 minutes and query Daraja
    to resolve their status. Prevents funds from being stuck in limbo.
    """
    cutoff = timezone.now() - timedelta(minutes=2)
    pending_txns = Transaction.objects.filter(
        status=Transaction.Status.PENDING,
        created_at__lt=cutoff,
    )

    resolved_count = 0
    for txn in pending_txns:
        try:
            client = DarajaClient()
            status_data = client.query_status(txn.mpesa_receipt)

            result_code = status_data.get("ResultCode")
            result_desc = status_data.get("ResultDesc", "")

            if result_code == "0":
                # Transaction was successful
                txn.status = Transaction.Status.CONFIRMED
                txn.mpesa_result_code = result_code
                txn.mpesa_result_desc = result_desc
                txn.save(update_fields=["status", "mpesa_result_code", "mpesa_result_desc"])

                # Credit the user's wallet
                wallet = Wallet.objects.get(user=txn.user)
                LedgerEntry.objects.create(
                    wallet=wallet,
                    entry_type=LedgerEntry.EntryType.CREDIT,
                    amount=txn.amount,
                    description=f"M-Pesa deposit (resolved) {txn.mpesa_receipt}",
                    transaction_id=str(txn.id),
                )
                resolved_count += 1
                logger.info(f"Resolved PENDING deposit {txn.id} → CONFIRMED")

            elif result_code == "1":
                # Transaction failed
                txn.status = Transaction.Status.FAILED
                txn.mpesa_result_code = result_code
                txn.mpesa_result_desc = result_desc
                txn.save(update_fields=["status", "mpesa_result_code", "mpesa_result_desc"])
                resolved_count += 1
                logger.warning(f"Resolved PENDING deposit {txn.id} → FAILED: {result_desc}")

            else:
                # Still pending at Daraja — skip for now
                logger.info(f"Transaction {txn.id} still pending at Daraja ({result_code})")

        except Exception as e:
            logger.error(f"Failed to resolve transaction {txn.id}: {e}")

    logger.info(f"resolve_pending_transactions: {resolved_count}/{pending_txns.count()} resolved")
    return {"resolved": resolved_count, "total": pending_txns.count()}