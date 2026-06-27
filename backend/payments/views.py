"""
Payment views — deposit, withdrawal, and M-Pesa callback endpoints.
"""

import json
import logging

from django.views.decorators.csrf import csrf_exempt
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from payments import services
from payments.serializers import DepositSerializer, WithdrawSerializer

logger = logging.getLogger(__name__)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def deposit(request):
    """Initiate an M-Pesa STK Push deposit."""
    serializer = DepositSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    try:
        result = services.initiate_deposit(
            user=request.user,
            amount=serializer.validated_data["amount"],
            phone_number=serializer.validated_data.get("phone_number"),
            idempotency_key=serializer.validated_data.get("idempotency_key"),
        )
        return Response(result, status=status.HTTP_200_OK)
    except Exception as e:
        logger.error(f"Deposit failed: {e}")
        return Response({"detail": str(e)}, status=status.HTTP_502_BAD_GATEWAY)


@api_view(["POST"])
@permission_classes([IsAuthenticated])
def withdraw(request):
    """Initiate an M-Pesa B2C withdrawal."""
    serializer = WithdrawSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    try:
        result = services.initiate_withdrawal(
            user=request.user,
            amount=serializer.validated_data["amount"],
            phone_number=serializer.validated_data.get("phone_number"),
            idempotency_key=serializer.validated_data.get("idempotency_key"),
        )
        return Response(result, status=status.HTTP_200_OK)
    except Exception as e:
        logger.error(f"Withdrawal failed: {e}")
        return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)


@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])
def mpesa_callback(request):
    """
    M-Pesa STK Push callback URL.
    Safaricom calls this after the user enters their PIN.
    """
    logger.info(f"M-Pesa callback received: {json.dumps(request.data)}")
    try:
        result = services.handle_deposit_callback(request.data)
        return Response(result)
    except Exception as e:
        logger.error(f"Callback processing failed: {e}")
        return Response({"status": "error", "message": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])
def mpesa_result(request):
    """
    M-Pesa B2C result URL.
    Safaricom calls this with the result of a B2C payment.
    """
    logger.info(f"M-Pesa B2C result received: {json.dumps(request.data)}")
    try:
        result = services.handle_withdrawal_result(request.data)
        return Response(result)
    except Exception as e:
        logger.error(f"B2C result processing failed: {e}")
        return Response({"status": "error", "message": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


@csrf_exempt
@api_view(["POST"])
@permission_classes([AllowAny])
def mpesa_timeout(request):
    """
    M-Pesa B2C timeout URL.
    Called if the B2C request times out.
    """
    logger.warning(f"M-Pesa B2C timeout received: {json.dumps(request.data)}")
    return Response({"status": "timeout_received"})