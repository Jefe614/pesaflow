"""
Structured logging middleware for PesaFlow.
Emits a JSON log line per request with user_id, endpoint, latency, txn_id, etc.
"""

import logging
import time
import uuid

from django.utils.deprecation import MiddlewareMixin

logger = logging.getLogger(__name__)


class StructuredLoggingMiddleware(MiddlewareMixin):
    """Logs every API request as a structured JSON line."""

    def process_request(self, request):
        request._pesaflow_start_time = time.time()
        request._pesaflow_request_id = str(uuid.uuid4())[:8]

    def process_response(self, request, response):
        start_time = getattr(request, "_pesaflow_start_time", None)
        if start_time:
            latency_ms = int((time.time() - start_time) * 1000)
        else:
            latency_ms = 0

        user_id = None
        if hasattr(request, "user") and request.user.is_authenticated:
            user_id = str(request.user.id)

        log_data = {
            "request_id": getattr(request, "_pesaflow_request_id", None),
            "method": request.method,
            "path": request.path,
            "status_code": response.status_code,
            "latency_ms": latency_ms,
            "user_id": user_id,
        }

        logger.info("api_request", extra=log_data)
        return response

    def process_exception(self, request, exception):
        logger.error(
            "api_exception",
            extra={
                "path": request.path,
                "method": request.method,
                "error": str(exception),
            },
        )