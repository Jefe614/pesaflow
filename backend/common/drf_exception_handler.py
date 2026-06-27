"""
Custom DRF exception handler that returns consistent JSON error responses
matching PesaFlow's error contract: { "code": "...", "detail": "..." }
"""

import logging

from rest_framework.views import exception_handler

logger = logging.getLogger(__name__)


def pesaflow_exception_handler(exc, context):
    """
    Wrap DRF's default handler so every error response has a uniform shape.
    """
    response = exception_handler(exc, context)

    if response is not None:
        # Normalise detail – DRF sometimes returns a list, sometimes a string.
        detail = response.data

        # If detail is a dict with a single key that is not 'detail', try to
        # wrap it for consistency.
        if isinstance(detail, dict) and "detail" not in detail:
            detail = {"detail": detail}

        response.data = {
            "code": getattr(exc, "code", "error"),
            "detail": detail,
        }

    return response