from django.apps import AppConfig


class AuditConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'audit'

    def ready(self):
        # Connect audit signal handlers to Wallet, LedgerEntry, Transaction
        from audit.signals import connect_audit_signals
        connect_audit_signals()