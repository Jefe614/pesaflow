from decimal import Decimal

from rest_framework import serializers


class DepositSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("10.00"))
    phone_number = serializers.CharField(required=False, max_length=15)
    idempotency_key = serializers.CharField(required=False, max_length=255)


class WithdrawSerializer(serializers.Serializer):
    amount = serializers.DecimalField(max_digits=12, decimal_places=2, min_value=Decimal("10.00"))
    phone_number = serializers.CharField(required=False, max_length=15)
    idempotency_key = serializers.CharField(required=False, max_length=255)