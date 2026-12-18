"""
In-memory rate limiting middleware.

Provides a simple token-bucket rate limiter per client IP.
For production deployments, replace with a distributed limiter (e.g., Redis + slowapi).
"""

import asyncio
import time
from dataclasses import dataclass, field
from typing import Dict, Optional

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import settings


@dataclass
class TokenBucket:
    """Token bucket rate limiter state for one client."""
    tokens: float
    last_refill: float = field(default_factory=time.monotonic)


class RateLimiter:
    """In-memory token bucket rate limiter."""

    def __init__(
        self,
        rate: int = 100,
        window_seconds: int = 60,
        block_duration_seconds: int = 60,
    ):
        self.rate = rate
        self.window_seconds = window_seconds
        self.block_duration_seconds = block_duration_seconds
        self._buckets: Dict[str, TokenBucket] = {}
        self._blocked: Dict[str, float] = {}  # ip -> unblock_time
        self._lock = asyncio.Lock()

    def _refill(self, bucket: TokenBucket) -> None:
        now = time.monotonic()
        elapsed = now - bucket.last_refill
        bucket.tokens = min(
            self.rate,
            bucket.tokens + elapsed * (self.rate / self.window_seconds)
        )
        bucket.last_refill = now

    async def allow(self, client_ip: str) -> bool:
        """Check if a request from client_ip is allowed. Returns True if allowed."""
        if not settings.rate_limit_enabled:
            return True

        async with self._lock:
            now = time.monotonic()

            # Check if currently blocked
            if client_ip in self._blocked:
                if now < self._blocked[client_ip]:
                    return False
                # Block expired
                del self._blocked[client_ip]

            bucket = self._buckets.get(client_ip)
            if bucket is None:
                bucket = TokenBucket(tokens=float(self.rate))
                self._buckets[client_ip] = bucket

            self._refill(bucket)

            if bucket.tokens >= 1:
                bucket.tokens -= 1
                return True

            # Rate exceeded - block for configured duration
            self._blocked[client_ip] = now + self.block_duration_seconds
            return False


# Global rate limiter instance
rate_limiter = RateLimiter(
    rate=settings.rate_limit_requests,
    window_seconds=settings.rate_limit_window_seconds,
    block_duration_seconds=settings.rate_limit_window_seconds,
)


class RateLimitMiddleware(BaseHTTPMiddleware):
    """FastAPI middleware that enforces per-IP rate limits."""

    async def dispatch(self, request: Request, call_next) -> Response:
        # Skip rate limiting for health check
        if request.url.path == "/health":
            return await call_next(request)

        client_ip = request.client.host if request.client else "unknown"

        if await rate_limiter.allow(client_ip):
            return await call_next(request)

        return Response(
            content='{"detail": "Rate limit exceeded"}',
            status_code=429,
            media_type="application/json",
            headers={"Retry-After": str(settings.rate_limit_window_seconds)},
        )
