"""
Authentication services — all business logic lives here, not in views.
Handles registration, login with brute-force protection, and token management.
"""

from datetime import timedelta

from django.conf import settings
from django.contrib.auth import authenticate
from django.utils import timezone
from rest_framework_simplejwt.tokens import RefreshToken

from authentication.models import User
from common.exceptions import AccountLocked


def register_user(phone_number: str, password: str) -> User:
    """Create a new user account. Wallet creation is handled by a signal."""
    if User.objects.filter(phone_number=phone_number).exists():
        from django.core.exceptions import ValidationError
        raise ValidationError("A user with this phone number already exists.")

    user = User.objects.create_user(
        phone_number=phone_number,
        password=password,
    )
    return user


def login_user(phone_number: str, password: str, request=None):
    """
    Authenticate a user with brute-force lockout protection.
    Returns (user, tokens) on success.
    Raises AccountLocked if the account is locked.
    """
    try:
        user = User.objects.get(phone_number=phone_number)
    except User.DoesNotExist:
        return None, None

    # Check if account is locked
    if user.locked_until and user.locked_until > timezone.now():
        raise AccountLocked()

    user = authenticate(request=request, phone_number=phone_number, password=password)

    if user is None:
        # Increment failed attempts
        user.failed_login_attempts += 1
        max_attempts = getattr(settings, "MAX_LOGIN_ATTEMPTS", 5)
        lockout_minutes = getattr(settings, "ACCOUNT_LOCKOUT_MINUTES", 30)

        if user.failed_login_attempts >= max_attempts:
            user.locked_until = timezone.now() + timedelta(minutes=lockout_minutes)
            user.failed_login_attempts = 0  # Reset after lockout set

        user.save(update_fields=["failed_login_attempts", "locked_until"])
        return None, None

    # Successful login — reset failure counter
    if user.failed_login_attempts > 0 or user.locked_until is not None:
        user.failed_login_attempts = 0
        user.locked_until = None
        user.save(update_fields=["failed_login_attempts", "locked_until"])

    tokens = get_tokens_for_user(user)
    return user, tokens


def get_tokens_for_user(user):
    """Generate access + refresh JWT token pair."""
    refresh = RefreshToken.for_user(user)
    return {
        "access": str(refresh.access_token),
        "refresh": str(refresh),
    }


def refresh_tokens(refresh_token_str: str):
    """Given a valid refresh token, return a new token pair."""
    token = RefreshToken(refresh_token_str)
    return {
        "access": str(token.access_token),
        "refresh": str(token),
    }