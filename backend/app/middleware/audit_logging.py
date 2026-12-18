"""
Request audit logging middleware.

Logs all HTTP requests to the audit log (AuditLog model) for security monitoring.
Logs: method, path, client IP, user agent, response status, duration.
"""

import time
import uuid
import logging
from typing import Optional

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.db.database import db
from app.models.models import AuditLog, AuditAction
from app.services.auth import decode_token

logger = logging.getLogger(__name__)


class AuditLoggingMiddleware(BaseHTTPMiddleware):
    """Middleware that logs all API requests to the audit log."""

    # Paths that should not be audit logged (health checks, docs, etc.)
    SKIP_PATHS = {"/health", "/docs", "/redoc", "/openapi.json", "/favicon.ico"}

    async def dispatch(self, request: Request, call_next) -> Response:
        # Skip audit logging for excluded paths
        if request.url.path in self.SKIP_PATHS:
            return await call_next(request)

        start_time = time.monotonic()
        client_ip = request.client.host if request.client else "unknown"
        user_agent = request.headers.get("user-agent", "unknown")
        method = request.method
        path = request.url.path

        # Try to extract user_id from Authorization header for authenticated requests
        user_id: Optional[uuid.UUID] = None
        auth_header = request.headers.get("authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:]
            try:
                payload = decode_token(token)
                if payload and payload.sub:
                    user_id = payload.sub
            except Exception:
                pass  # Invalid token - proceed without user_id

        # Process the request
        response = await call_next(request)

        duration_ms = int((time.monotonic() - start_time) * 1000)

        # Write audit log entry using async DB session
        try:
            async with db.session() as session:
                entry = AuditLog(
                    user_id=user_id,
                    action=AuditAction.API_REQUEST,
                    resource_type="api",
                    resource_id=None,
                    details={
                        "method": method,
                        "path": path,
                        "status_code": response.status_code,
                        "duration_ms": duration_ms,
                    },
                    ip_address=client_ip,
                    user_agent=user_agent,
                    success=200 <= response.status_code < 400,
                    error_message=None if response.status_code < 400 else f"HTTP {response.status_code}",
                )
                session.add(entry)
        except Exception as e:
            # Audit logging failure should be logged but not break the request
            logger.error(f"Failed to write audit log entry for {method} {path}: {e}")

        return response
