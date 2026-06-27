"""
Payment services — handles deposits (STK Push) and withdrawals (B2C).
Coordinates between Daraja API, Transaction model, and Wallet ledger.
"""

import logging
from decimal import Decimal

from django.db import transaction as db_transaction
from django.db.utils import IntegrityError

from common.exceptions import InsufficientBalance
from payments.daraja import DarajaClient
from payments.models import Transaction
from wallet.models import LedgerEntry, Wallet

logger = logging.getLogger(__name__)


def _get_or_create_transaction(idempotency_key: str, **defaults) -> tuple[Transaction, bool]:
    """
    Idempotent transaction creation.
    Returns (transaction, created). If the key already exists, returns the
    existing transaction without hitting Daraja again.
    """
    if not idempotency_key:
        return Transaction.objects.create(**defaults), True

    try:
        with db_transaction.atomic():
            txn = Transaction.objects.create(
                idempotency_key=idempotency_key,
                **defaults,
            )
        return txn, True
    except IntegrityError:
        txn = Transaction.objects.get(idempotency_key=idempotency_key)
        logger.info(f"Idempotent replay: transaction {txn.id} already exists for key {idempotency_key}")
        return txn, False


def initiate_deposit(
    user,
    amount: Decimal,
    phone_number: str = None,
    idempotency_key: str = None,
) -> dict:
    """
    Initiate a deposit via M-Pesa STK Push.
    Creates a PENDING transaction and sends STK Push to the user's phone.
    Idempotent: re-submitting the same idempotency_key returns the original result.
    """
    if not phone_number:
        phone_number = user.phone_number

    txn, created = _get_or_create_transaction(
        idempotency_key=idempotency_key,
        user=user,
        transaction_type=Transaction.Type.DEPOSIT,
        amount=amount,
        status=Transaction.Status.PENDING,
    )

    if not created:
        return {
            "transaction_id": str(txn.id),
            "status": txn.status,
            "checkout_request_id": txn.mpesa_receipt,
            "customer_message": "Duplicate request — original transaction returned.",
        }

    client = DarajaClient()
    try:
        daraja_response = client.stk_push(
            phone_number=phone_number,
            amount=float(amount),
            account_ref=f"PF_{str(txn.id)[:8].upper()}",
        )
    except Exception as e:
        txn.status = Transaction.Status.FAILED
        txn.mpesa_result_desc = str(e)
        txn.save(update_fields=["status", "mpesa_result_desc", "updated_at"])
        raise

    checkout_id = daraja_response.get("CheckoutRequestID")
    if checkout_id:
        txn.mpesa_receipt = checkout_id
        txn.callback_payload = daraja_response
        txn.save(update_fields=["mpesa_receipt", "callback_payload", "updated_at"])

    return {
        "transaction_id": str(txn.id),
        "status": txn.status,
        "checkout_request_id": checkout_id,
        "customer_message": daraja_response.get(
            "CustomerMessage", "STK Push sent. Enter your M-Pesa PIN to complete."
        ),
    }


def handle_deposit_callback(data: dict) -> dict:
    """
    Process M-Pesa STK Push callback.
    Entire handler runs inside a single atomic block so select_for_update works.
    """
    body = data.get("Body", {})
    stk_callback = body.get("stkCallback", {})
    checkout_id = stk_callback.get("CheckoutRequestID", "")
    result_code = stk_callback.get("ResultCode", 1)
    result_desc = stk_callback.get("ResultDesc", "")

    logger.info(f"STK callback: checkout_id={checkout_id} result_code={result_code} desc={result_desc}")

    with db_transaction.atomic():
        try:
            txn = Transaction.objects.select_for_update().get(mpesa_receipt=checkout_id)
        except Transaction.DoesNotExist:
            logger.error(f"STK callback: no transaction found for CheckoutRequestID={checkout_id}")
            return {"status": "error", "message": "Transaction not found"}

        if txn.status in (Transaction.Status.CONFIRMED, Transaction.Status.FAILED):
            logger.warning(f"STK callback: txn {txn.id} already terminal ({txn.status}), ignoring")
            return {"status": "ok", "transaction_status": txn.status, "duplicate": True}

        txn.mpesa_result_code = str(result_code)
        txn.mpesa_result_desc = result_desc
        txn.callback_payload = data

        if result_code == 0:
            items = stk_callback.get("CallbackMetadata", {}).get("Item", [])
            mpesa_receipt = next(
                (i.get("Value", "") for i in items if i.get("Name") == "MpesaReceiptNumber"),
                "",
            )
            txn.mpesa_receipt = mpesa_receipt
            txn.status = Transaction.Status.CONFIRMED
            txn.save(update_fields=[
                "status", "mpesa_receipt", "mpesa_result_code",
                "mpesa_result_desc", "callback_payload", "updated_at",
            ])
            wallet = Wallet.objects.get(user=txn.user)
            LedgerEntry.objects.create(
                wallet=wallet,
                entry_type=LedgerEntry.EntryType.CREDIT,
                amount=txn.amount,
                description=f"M-Pesa deposit {mpesa_receipt}",
                transaction_id=str(txn.id),
            )
            logger.info(f"Deposit confirmed: txn={txn.id} receipt={mpesa_receipt} amount={txn.amount}")
        else:
            txn.status = Transaction.Status.FAILED
            txn.save(update_fields=[
                "status", "mpesa_result_code", "mpesa_result_desc",
                "callback_payload", "updated_at",
            ])
            logger.warning(f"Deposit failed: txn={txn.id} result_code={result_code} desc={result_desc}")

    return {"status": "ok", "transaction_status": txn.status}


def initiate_withdrawal(
    user,
    amount: Decimal,
    phone_number: str = None,
    idempotency_key: str = None,
) -> dict:
    """
    Initiate a withdrawal to M-Pesa via B2C.
    Holds funds immediately (DEBIT ledger entry) to prevent double-spend.
    Transaction stays HELD until handle_withdrawal_result() fires.
    If B2C call fails synchronously, the hold is reversed immediately.
    """
    if not phone_number:
        phone_number = user.phone_number

    # Idempotency check before touching the DB
    if idempotency_key:
        existing = Transaction.objects.filter(idempotency_key=idempotency_key).first()
        if existing:
            logger.info(f"Idempotent withdrawal replay: txn={existing.id}")
            return {
                "transaction_id": str(existing.id),
                "status": existing.status,
                "amount": str(existing.amount),
                "detail": "Duplicate request — original transaction returned.",
            }

    with db_transaction.atomic():
        wallet = Wallet.objects.select_for_update().get(user=user)

        if wallet.balance < amount:
            raise InsufficientBalance(
                f"Insufficient balance: available {wallet.balance}, requested {amount}"
            )

        txn = Transaction.objects.create(
            user=user,
            transaction_type=Transaction.Type.WITHDRAWAL,
            amount=amount,
            status=Transaction.Status.HELD,
            idempotency_key=idempotency_key,
        )
        LedgerEntry.objects.create(
            wallet=wallet,
            entry_type=LedgerEntry.EntryType.DEBIT,
            amount=amount,
            description=f"Withdrawal hold — {str(txn.id)[:8]}",
            transaction_id=str(txn.id),
        )

    # Send B2C outside the atomic block — network I/O must not hold DB locks
    client = DarajaClient()
    try:
        daraja_response = client.b2c_payment(
            phone_number=phone_number,
            amount=float(amount),
        )
    except Exception as e:
        logger.error(f"B2C call failed for txn={txn.id}: {e}")
        with db_transaction.atomic():
            wallet = Wallet.objects.get(user=user)
            txn.status = Transaction.Status.FAILED
            txn.mpesa_result_desc = str(e)
            txn.save(update_fields=["status", "mpesa_result_desc", "updated_at"])
            LedgerEntry.objects.create(
                wallet=wallet,
                entry_type=LedgerEntry.EntryType.CREDIT,
                amount=amount,
                description=f"Reversal — B2C failed {str(txn.id)[:8]}",
                transaction_id=str(txn.id),
            )
        raise

    conversation_id = daraja_response.get("ConversationID", "")
    originator_id = daraja_response.get("OriginatorConversationID", "")
    txn.mpesa_receipt = conversation_id or originator_id
    txn.callback_payload = daraja_response
    txn.save(update_fields=["mpesa_receipt", "callback_payload", "updated_at"])

    logger.info(f"B2C initiated: txn={txn.id} conversation_id={conversation_id}")

    return {
        "transaction_id": str(txn.id),
        "status": txn.status,
        "amount": str(amount),
        "detail": "Withdrawal initiated. Funds will be sent to your M-Pesa shortly.",
    }


def handle_withdrawal_result(data: dict) -> dict:
    """
    Process B2C result callback from M-Pesa.
    On success: HELD → CONFIRMED.
    On failure: HELD → FAILED + reverse the debit.
    """
    result = data.get("Result", {})
    result_code = result.get("ResultCode", 1)
    result_desc = result.get("ResultDesc", "")
    transaction_id = result.get("TransactionID", "")
    conversation_id = result.get("ConversationID", "")

    logger.info(f"B2C result: conversation_id={conversation_id} result_code={result_code}")

    with db_transaction.atomic():
        try:
            txn = Transaction.objects.select_for_update().get(mpesa_receipt=conversation_id)
        except Transaction.DoesNotExist:
            logger.error(f"B2C result: no transaction found for ConversationID={conversation_id}")
            return {"status": "error", "message": "Transaction not found"}

        if txn.status in (Transaction.Status.CONFIRMED, Transaction.Status.FAILED):
            logger.warning(f"B2C result: txn {txn.id} already terminal ({txn.status}), ignoring")
            return {"status": "ok", "transaction_status": txn.status, "duplicate": True}

        txn.mpesa_result_code = str(result_code)
        txn.mpesa_result_desc = result_desc
        txn.callback_payload = data

        if result_code == 0:
            if transaction_id:
                txn.mpesa_receipt = transaction_id
            txn.status = Transaction.Status.CONFIRMED
            txn.save(update_fields=[
                "status", "mpesa_receipt", "mpesa_result_code",
                "mpesa_result_desc", "callback_payload", "updated_at",
            ])
            logger.info(f"Withdrawal confirmed: txn={txn.id} mpesa_id={transaction_id}")
            return {"status": "ok", "transaction_status": txn.status}
        else:
            wallet = Wallet.objects.get(user=txn.user)
            txn.status = Transaction.Status.FAILED
            txn.save(update_fields=[
                "status", "mpesa_result_code", "mpesa_result_desc",
                "callback_payload", "updated_at",
            ])
            LedgerEntry.objects.create(
                wallet=wallet,
                entry_type=LedgerEntry.EntryType.CREDIT,
                amount=txn.amount,
                description=f"Reversal — B2C failed {str(txn.id)[:8]}",
                transaction_id=str(txn.id),
            )
            logger.warning(f"Withdrawal failed+reversed: txn={txn.id} result_code={result_code}")
            return {"status": "ok", "transaction_status": txn.status, "reversed": True}