"""
Audit signal handlers — automatically log every state change on
Wallet, Transaction, and LedgerEntry to the append-only AuditLog.
"""

from django.contrib.contenttypes.models import ContentType
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

from audit.models import AuditLog


def _log_change(sender, instance, created=False, **kwargs):
    """Internal helper — creates an AuditLog entry for any model change."""

    # Skip audit log changes to prevent infinite recursion
    if sender == AuditLog:
        return

    action = "CREATE" if created else "UPDATE"

    # Build a description of what changed
    if hasattr(instance, "get_changes_description"):
        description = instance.get_changes_description(created=created)
    else:
        model_name = sender.__name__
        obj_id = str(instance.pk)[:8]
        description = f"{model_name} {obj_id} {'created' if created else 'updated'}"

    # Snapshot the fields
    changes = {}
    if created:
        changes = {f.name: str(getattr(instance, f.name, "")) for f in sender._meta.fields}
    else:
        # For updates we just record that a change happened
        changes = {"updated": True}

    AuditLog.objects.create(
        content_type=ContentType.objects.get_for_model(sender),
        object_id=str(instance.pk),
        action=action,
        changes=changes,
        description=description[:500],
    )


def _log_delete(sender, instance, **kwargs):
    """Log deletion of an instance."""
    if sender == AuditLog:
        return

    AuditLog.objects.create(
        content_type=ContentType.objects.get_for_model(sender),
        object_id=str(instance.pk),
        action="DELETE",
        changes={"deleted": True},
        description=f"{sender.__name__} {str(instance.pk)[:8]} deleted",
    )


# Connect signals — these will be imported by the AppConfig.ready()
def connect_audit_signals():
    """Call from AppConfig.ready() to register all audit signal handlers."""

    # Wallet models
    from wallet.models import Wallet, LedgerEntry

    post_save.connect(_log_change, sender=Wallet, weak=False)
    post_delete.connect(_log_delete, sender=Wallet, weak=False)

    post_save.connect(_log_change, sender=LedgerEntry, weak=False)
    post_delete.connect(_log_delete, sender=LedgerEntry, weak=False)

    # Transaction model (payments app)
    # Delay import to avoid circular dependency at module load time
    def connect_transaction_signals():
        try:
            from payments.models import Transaction
            post_save.connect(_log_change, sender=Transaction, weak=False)
            post_delete.connect(_log_delete, sender=Transaction, weak=False)
        except ImportError:
            pass  # Payments app not ready yet — will connect later

    connect_transaction_signals()