"""
Reconciliation Celery tasks.
Runs nightly at midnight: compares the day's ledger entries against
M-Pesa's transaction history and flags mismatches.
"""

import logging
from datetime import date, datetime, timedelta

import requests
from celery import shared_task
from django.conf import settings
from django.db.models import Sum

from payments.models import Transaction
from reconciliation.models import ReconciliationReport
from wallet.models import LedgerEntry, Wallet

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def reconcile_ledger(self, report_date: str = None):
    """
    Nightly reconciliation: compare our ledger against M-Pesa's records.
    Runs automatically via Celery Beat at midnight.
    """
    if report_date:
        target_date = datetime.strptime(report_date, "%Y-%m-%d").date()
    else:
        target_date = date.today() - timedelta(days=1)

    logger.info(f"Starting reconciliation for {target_date}")

    # Check if already reconciled
    existing = ReconciliationReport.objects.filter(date=target_date).first()
    if existing and existing.status in (
        ReconciliationReport.Status.COMPLETED,
        ReconciliationReport.Status.MISMATCH_FOUND,
    ):
        logger.info(f"Reconciliation for {target_date} already exists ({existing.status})")
        return {"status": "skipped", "reason": "already_reconciled"}

    # Create or reset report
    report, _ = ReconciliationReport.objects.get_or_create(
        date=target_date,
        defaults={"status": ReconciliationReport.Status.COMPLETED},
    )

    try:
        # 1. Gather ledger entries for the target date
        ledger_entries = LedgerEntry.objects.filter(
            created_at__date=target_date
        ).select_related("wallet__user")

        report.total_ledger_entries = ledger_entries.count()
        report.total_ledger_credits = (
            ledger_entries.filter(entry_type=LedgerEntry.EntryType.CREDIT)
            .aggregate(total=Sum("amount"))["total"] or 0
        )
        report.total_ledger_debits = (
            ledger_entries.filter(entry_type=LedgerEntry.EntryType.DEBIT)
            .aggregate(total=Sum("amount"))["total"] or 0
        )

        # 2. Gather M-Pesa transactions for the target date
        mpesa_txns = Transaction.objects.filter(
            created_at__date=target_date,
        )

        report.total_mpesa_transactions = mpesa_txns.count()
        report.total_mpesa_deposits = (
            mpesa_txns.filter(
                transaction_type=Transaction.Type.DEPOSIT,
                status=Transaction.Status.CONFIRMED,
            ).aggregate(total=Sum("amount"))["total"] or 0
        )
        report.total_mpesa_withdrawals = (
            mpesa_txns.filter(
                transaction_type=Transaction.Type.WITHDRAWAL,
                status=Transaction.Status.CONFIRMED,
            ).aggregate(total=Sum("amount"))["total"] or 0
        )

        # 3. Cross-check: every confirmed Transaction should have a matching LedgerEntry
        mismatches = []
        for txn in mpesa_txns.filter(status=Transaction.Status.CONFIRMED):
            matching_entry = ledger_entries.filter(transaction_id=str(txn.id)).first()
            if not matching_entry:
                mismatches.append({
                    "transaction_id": str(txn.id),
                    "type": txn.transaction_type,
                    "amount": str(txn.amount),
                    "issue": "No matching ledger entry",
                })
                report.matched_count -= 1
            else:
                report.matched_count += 1

        # Check ledger entries without a matching transaction
        for entry in ledger_entries.filter(transaction_id__isnull=False):
            if not mpesa_txns.filter(id=entry.transaction_id).exists():
                mismatches.append({
                    "ledger_entry_id": str(entry.id),
                    "type": entry.entry_type,
                    "amount": str(entry.amount),
                    "issue": "No matching transaction record",
                })

        report.mismatched_count = len(mismatches)
        report.mismatches = mismatches[:100]  # Limit to 100 mismatches in report

        # 4. Determine overall status
        if mismatches:
            report.status = ReconciliationReport.Status.MISMATCH_FOUND
        else:
            report.status = ReconciliationReport.Status.COMPLETED

        report.save()
        logger.info(
            f"Reconciliation {target_date}: {report.matched_count} matched, "
            f"{report.mismatched_count} mismatched — {report.status}"
        )

    except Exception as e:
        report.status = ReconciliationReport.Status.FAILED
        report.error_message = str(e)
        report.save()
        logger.error(f"Reconciliation failed for {target_date}: {e}")
        raise self.retry(exc=e)

    return {
        "status": report.status,
        "date": str(target_date),
        "matched": report.matched_count,
        "mismatched": report.mismatched_count,
    }