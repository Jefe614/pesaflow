"""
Wallet services — all business logic for balance queries and transfers.
Transfers use SELECT FOR UPDATE with deterministic ordering (prevents deadlocks)
and are wrapped in an atomic transaction.
"""

from decimal import Decimal

from django.db import transaction

from common.exceptions import DuplicateTransaction, InsufficientBalance
from wallet.models import LedgerEntry, Wallet


def get_wallet_for_user(user) -> Wallet:
    """Return the user's wallet (auto-created on registration via signal)."""
    wallet, _ = Wallet.objects.get_or_create(user=user)
    return wallet


def get_balance(user) -> Decimal:
    """Get the derived balance for a user's wallet."""
    wallet = get_wallet_for_user(user)
    return wallet.balance


def transfer(sender, recipient_phone: str, amount: Decimal, idempotency_key: str = None):
    """
    Atomically transfer funds from sender to recipient.
    Uses SELECT FOR UPDATE with deterministic wallet ordering to prevent deadlocks.
    Returns a dict with success info.
    """
    if amount <= 0:
        raise ValueError("Amount must be positive")

    sender_wallet = get_wallet_for_user(sender)

    # Get recipient by phone number
    from authentication.models import User

    try:
        recipient_user = User.objects.get(phone_number=recipient_phone)
    except User.DoesNotExist:
        raise ValueError("Recipient not found")

    if recipient_user == sender:
        raise ValueError("Cannot transfer to yourself")

    recipient_wallet = get_wallet_for_user(recipient_user)

    # Use atomic transaction with row-level locks in deterministic order
    wallets = sorted([sender_wallet, recipient_wallet], key=lambda w: str(w.id))

    with transaction.atomic():
        # Lock both wallets in deterministic order — prevents deadlocks
        locked = Wallet.objects.select_for_update().filter(
            id__in=[w.id for w in wallets]
        ).order_by("id")

        # Re-fetch locked instances
        locked_map = {str(w.id): w for w in locked}
        sender_locked = locked_map[str(sender_wallet.id)]
        recipient_locked = locked_map[str(recipient_wallet.id)]

        # Check balance before proceeding
        if sender_locked.balance < amount:
            raise InsufficientBalance(
                f"Balance {sender_locked.balance} < {amount}. "
                f"Top up your wallet to continue."
            )

        # Create debit entry on sender
        LedgerEntry.objects.create(
            wallet=sender_locked,
            entry_type=LedgerEntry.EntryType.DEBIT,
            amount=amount,
            description=f"Transfer to {recipient_phone}",
        )

        # Create credit entry on recipient
        LedgerEntry.objects.create(
            wallet=recipient_locked,
            entry_type=LedgerEntry.EntryType.CREDIT,
            amount=amount,
            description=f"Transfer from {sender.phone_number}",
        )

    return {
        "sender": sender.phone_number,
        "recipient": recipient_phone,
        "amount": str(amount),
        "new_balance": str(sender_locked.balance - amount),
    }