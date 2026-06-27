"""
Wallet views — thin layer over wallet services.
"""

from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from wallet import services
from wallet.serializers import TransferSerializer


@api_view(["GET"])
def balance(request):
    """Get the derived balance for the authenticated user's wallet."""
    bal = services.get_balance(request.user)
    return Response({"balance": str(bal), "phone_number": request.user.phone_number})


@api_view(["POST"])
def transfer(request):
    """Send funds to another PesaFlow user."""
    serializer = TransferSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    try:
        result = services.transfer(
            sender=request.user,
            recipient_phone=serializer.validated_data["recipient"],
            amount=serializer.validated_data["amount"],
            idempotency_key=serializer.validated_data.get("idempotency_key"),
        )
        return Response(result, status=status.HTTP_200_OK)
    except ValueError as e:
        return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)
    except Exception as e:
        return Response({"detail": str(e)}, status=status.HTTP_402_PAYMENT_REQUIRED)