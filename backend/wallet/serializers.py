from decimal import Decimal

from rest_framework import serializers


class TransferSerializer(serializers.Serializer):
    recipient = serializers.CharField(max_length=15)
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("0.01"))
    idempotency_key = serializers.CharField(required=False, max_length=255)

    def validate_recipient(self, value):
        if not value.startswith("254") or len(value) != 12:
            raise serializers.ValidationError(
                "Recipient must be a 12-digit Kenyan number starting with 254."
            )
        return value