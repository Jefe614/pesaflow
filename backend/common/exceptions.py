"""
Custom exceptions used across the entire PesaFlow system.
Each carries a machine-readable code and a user-facing detail message.
"""

from rest_framework.exceptions import APIException


class PesaFlowException(APIException):
    """Base exception for all application-level errors."""

    status_code = 400
    default_code = "error"

    def __init__(self, detail=None, code=None):
        self.detail = detail or self.default_detail
        if code:
            self.code = code
        super().__init__(self.detail, code=self.code)


class InsufficientBalance(PesaFlowException):
    status_code = 402
    default_detail = "Insufficient balance to complete the transfer."
    default_code = "insufficient_balance"


class DuplicateTransaction(PesaFlowException):
    status_code = 409
    default_detail = "A transaction with this idempotency key was already processed."
    default_code = "duplicate_transaction"


class WalletLocked(PesaFlowException):
    status_code = 423
    default_detail = "Wallet is temporarily locked. Try again later."
    default_code = "wallet_locked"


class InvalidCallback(PesaFlowException):
    status_code = 422
    default_detail = "Invalid callback payload received from M-Pesa."
    default_code = "invalid_callback"


class AccountLocked(PesaFlowException):
    status_code = 423
    default_detail = "Account is locked due to too many failed login attempts. Try again in 30 minutes."
    default_code = "account_locked"


class ServiceUnavailable(PesaFlowException):
    status_code = 503
    default_detail = "External payment service is temporarily unavailable."
    default_code = "service_unavailable"