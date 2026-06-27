"""
Daraja v2 API client — clean boundary around Safaricom's M-Pesa API.
If Safaricom changes their API, only this package needs to change.
"""

from .client import DarajaClient

__all__ = ("DarajaClient",)