"""
Authentication views — thin layer over services.
Only handles HTTP request/response; business logic lives in services.py.
"""

from rest_framework import status
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from authentication import services
from authentication.serializers import LoginSerializer, RegisterSerializer, TokenRefreshSerializer
from common.exceptions import AccountLocked


@api_view(["POST"])
@permission_classes([AllowAny])
def register(request):
    """Register a new user with phone_number + password."""
    serializer = RegisterSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    try:
        user = services.register_user(
            phone_number=serializer.validated_data["phone_number"],
            password=serializer.validated_data["password"],
        )
    except Exception as e:
        return Response({"detail": str(e)}, status=status.HTTP_400_BAD_REQUEST)

    tokens = services.get_tokens_for_user(user)
    return Response(
        {
            "phone_number": user.phone_number,
            "access": tokens["access"],
            "refresh": tokens["refresh"],
        },
        status=status.HTTP_201_CREATED,
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def login(request):
    """Authenticate user and return JWT token pair."""
    serializer = LoginSerializer(data=request.data, context={"request": request})
    serializer.is_valid(raise_exception=True)

    try:
        user, tokens = services.login_user(
            phone_number=serializer.validated_data["phone_number"],
            password=serializer.validated_data["password"],
            request=request,
        )
    except AccountLocked as e:
        return Response({"detail": e.detail}, status=status.HTTP_423_LOCKED)

    if user is None or tokens is None:
        return Response(
            {"detail": "Invalid phone number or password."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    return Response(
        {
            "phone_number": user.phone_number,
            "access": tokens["access"],
            "refresh": tokens["refresh"],
        }
    )


@api_view(["POST"])
@permission_classes([AllowAny])
def token_refresh(request):
    """Refresh an expired access token using a valid refresh token."""
    serializer = TokenRefreshSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)

    try:
        tokens = services.refresh_tokens(serializer.validated_data["refresh"])
    except Exception as e:
        return Response(
            {"detail": "Invalid or expired refresh token."},
            status=status.HTTP_401_UNAUTHORIZED,
        )

    return Response(tokens)