"""
Signal handlers for wallet auto-creation on user registration.
"""

from django.conf import settings
from django.db.models.signals import post_save
from django.dispatch import receiver


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def create_wallet_on_user_creation(sender, instance, created, **kwargs):
    """Auto-create a Wallet record whenever a new User is registered."""
    if created:
        from wallet.models import Wallet

        Wallet.objects.create(user=instance)