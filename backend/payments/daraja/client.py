"""
Daraja v2 API client.
Handles OAuth2 token generation, STK Push (deposits), and B2C (withdrawals).
All settings come from Django settings (MPESA_CONSUMER_KEY, etc.).
"""

import base64
import datetime
import hashlib
import json
import logging

import requests
from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

# Cache the access token for 55 minutes (Safaricom tokens expire after 60 min)
TOKEN_CACHE_KEY = "daraja_access_token"
TOKEN_CACHE_TTL = 55 * 60


class DarajaClient:
    """
    Thin wrapper around the Safaricom Daraja v2 API.
    """

    def __init__(self):
        self.consumer_key = settings.MPESA_CONSUMER_KEY
        self.consumer_secret = settings.MPESA_CONSUMER_SECRET
        self.passkey = settings.MPESA_PASSKEY
        self.shortcode = settings.MPESA_SHORTCODE
        self.environment = getattr(settings, "MPESA_ENVIRONMENT", "sandbox")
        self.callback_base = getattr(settings, "MPESA_CALLBACK_BASE_URL", "")

        if self.environment == "production":
            self.base_url = "https://api.safaricom.co.ke"
        else:
            self.base_url = "https://sandbox.safaricom.co.ke"

    # ------------------------------------------------------------------
    # Auth
    # ------------------------------------------------------------------
    def _get_access_token(self) -> str:
        """
        Get OAuth2 access token from Daraja.
        Cached in Redis for 55 minutes to avoid hitting rate limits.
        """
        token = cache.get(TOKEN_CACHE_KEY)
        if token:
            return token

        url = f"{self.base_url}/oauth/v1/generate?grant_type=client_credentials"
        credentials = f"{self.consumer_key}:{self.consumer_secret}"
        encoded_credentials = base64.b64encode(credentials.encode()).decode()

        headers = {"Authorization": f"Basic {encoded_credentials}"}

        try:
            resp = requests.get(url, headers=headers, timeout=10)
            resp.raise_for_status()
            token = resp.json().get("access_token")
            if token:
                cache.set(TOKEN_CACHE_KEY, token, TOKEN_CACHE_TTL)
                return token
        except requests.RequestException as e:
            logger.error(f"Daraja auth failed: {e}")
            raise

        raise RuntimeError("Failed to obtain Daraja access token")

    # ------------------------------------------------------------------
    # STK Push (used for deposits)
    # ------------------------------------------------------------------
    def _generate_password(self, timestamp: str) -> str:
        """Generate the base64-encoded password for STK Push."""
        data = f"{self.shortcode}{self.passkey}{timestamp}"
        return base64.b64encode(data.encode()).decode()

    def stk_push(
        self,
        phone_number: str,
        amount: float,
        account_ref: str,
        transaction_desc: str = "PesaFlow Deposit",
    ) -> dict:
        """
        Initiate an STK Push prompt to the user's phone.
        This is used for DEPOSITS — the user receives a prompt to enter M-Pesa PIN.
        """
        token = self._get_access_token()
        timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        password = self._generate_password(timestamp)

        url = f"{self.base_url}/mpesa/stkpush/v1/processrequest"

        # Normalize phone: remove leading 0 or +254, ensure 254 prefix
        phone = phone_number
        if phone.startswith("+"):
            phone = phone[1:]
        if phone.startswith("0"):
            phone = "254" + phone[1:]
        if not phone.startswith("254"):
            phone = "254" + phone

        payload = {
            "BusinessShortCode": self.shortcode,
            "Password": password,
            "Timestamp": timestamp,
            "TransactionType": "CustomerPayBillOnline",
            "Amount": int(amount),
            "PartyA": phone,
            "PartyB": self.shortcode,
            "PhoneNumber": phone,
            "CallBackURL": f"{self.callback_base}/api/v1/payments/mpesa/callback",
            "AccountReference": account_ref[:12],
            "TransactionDesc": transaction_desc[:13],
        }

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

        logger.info(f"STK Push request: {json.dumps(payload)}")

        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=15)
            resp.raise_for_status()
            result = resp.json()
            logger.info(f"STK Push response: {json.dumps(result)}")
            return result
        except requests.RequestException as e:
            logger.error(f"STK Push failed: {e}")
            if hasattr(e, "response") and e.response is not None:
                logger.error(f"Response: {e.response.text}")
            raise

    # ------------------------------------------------------------------
    # B2C (Business-to-Customer) — used for withdrawals
    # ------------------------------------------------------------------
    def b2c_payment(self, phone_number: str, amount: float, remarks: str = "PesaFlow Withdrawal") -> dict:
        """
        Send money from the business (PayBill) to a customer's M-Pesa account.
        This is used for WITHDRAWALS.
        """
        token = self._get_access_token()

        url = f"{self.base_url}/mpesa/b2c/v1/paymentrequest"

        # Normalize phone
        phone = phone_number
        if phone.startswith("+"):
            phone = phone[1:]
        if phone.startswith("0"):
            phone = "254" + phone[1:]
        if not phone.startswith("254"):
            phone = "254" + phone

        payload = {
            "InitiatorName": "testapi",
            "SecurityCredential": self._get_security_credential(),
            "CommandID": "BusinessPayment",
            "Amount": int(amount),
            "PartyA": self.shortcode,
            "PartyB": phone,
            "Remarks": remarks[:100],
            "QueueTimeOutURL": f"{self.callback_base}/api/v1/payments/mpesa/timeout",
            "ResultURL": f"{self.callback_base}/api/v1/payments/mpesa/result",
            "Occasion": remarks[:100],
        }

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

        logger.info(f"B2C request: {json.dumps(payload)}")

        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=15)
            resp.raise_for_status()
            result = resp.json()
            logger.info(f"B2C response: {json.dumps(result)}")
            return result
        except requests.RequestException as e:
            logger.error(f"B2C failed: {e}")
            if hasattr(e, "response") and e.response is not None:
                logger.error(f"Response: {e.response.text}")
            raise

    def _get_security_credential(self) -> str:
        return getattr(settings, "MPESA_SECURITY_CREDENTIAL", 
                   base64.b64encode(self.consumer_secret.encode()).decode())

    # ------------------------------------------------------------------
    # Transaction status query
    # ------------------------------------------------------------------
    def query_status(self, transaction_id: str) -> dict:
        """
        Query the status of a transaction using M-Pesa's receipt number.
        Used by Celery tasks to resolve PENDING transactions.
        """
        token = self._get_access_token()
        timestamp = datetime.datetime.now().strftime("%Y%m%d%H%M%S")
        password = self._generate_password(timestamp)

        url = f"{self.base_url}/mpesa/stkpushquery/v1/query"

        payload = {
            "BusinessShortCode": self.shortcode,
            "Password": password,
            "Timestamp": timestamp,
            "CheckoutRequestID": transaction_id,
        }

        headers = {
            "Authorization": f"Bearer {token}",
            "Content-Type": "application/json",
        }

        try:
            resp = requests.post(url, json=payload, headers=headers, timeout=10)
            resp.raise_for_status()
            return resp.json()
        except requests.RequestException as e:
            logger.error(f"Status query failed: {e}")
            raise