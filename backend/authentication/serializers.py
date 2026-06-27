"""
Authentication serializers for registration, login (JWT obtain), and token refresh.
"""

from django.conf import settings
from django.contrib.auth import authenticate
from rest_framework import serializers

from common.exceptions import AccountLocked


class RegisterSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=15)
    password = serializers.CharField(write_only=True, min_length=8)

    def validate_phone_number(self, value):
        """Basic validation — must start with 254 and be 12 digits."""
        if not value.startswith("254") or len(value) != 12:
            raise serializers.ValidationError(
                "Phone number must be a 12-digit Kenyan number starting with 254."
            )
        return value


class LoginSerializer(serializers.Serializer):
    phone_number = serializers.CharField(max_length=15)
    password = serializers.CharField(write_only=True)

    default_error_messages = {
        "invalid_credentials": "Invalid phone number or password.",
        "account_locked": "Account is locked due to too many failed attempts. Try again later.",
    }

    def validate(self, attrs):
        phone_number = attrs.get("phone_number")
        password = attrs.get("password")

        from authentication.models import User

        try:
            user = User.objects.get(phone_number=phone_number)
        except User.DoesNotExist:
            raise serializers.ValidationError(
                self.error_messages["invalid_credentials"], code="invalid_credentials"
            )

        # Check lockout
        from django.utils import timezone
        if user.locked_until and user.locked_until > timezone.now():
            raise AccountLocked()

        user = authenticate(
            request=self.context.get("request"),
            phone_number=phone_number,
            password=password,
        )

        if not user:
            raise serializers.ValidationError(
                self.error_messages["invalid_credentials"], code="invalid_credentials"
            )

        attrs["user"] = user
        return attrs


class TokenRefreshSerializer(serializers.Serializer):
    refresh = serializers.CharField()