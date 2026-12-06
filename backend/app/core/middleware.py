"""HTTP middleware for the FleetParts demo (Milestone 4).

- RequestContextMiddleware: assigns a correlation id per request and injects it
  into structured logs. Never logs bodies or headers.
- SecurityHeadersMiddleware: adds conservative security headers.
- BodyLimitMiddleware: enforces a max request body size to avoid abuse.
- RateLimiter: a lightweight in-memory sliding-window limiter used on sensitive
  endpoints (login, webhook management). For a local demo this is intentionally
  simple; it is not a production-grade distributed rate limiter.
"""

import time
import uuid
from collections import defaultdict, deque
from typing import Deque

from fastapi import HTTPException, Request
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import Response

from app.core.config import settings
from app.core.logging import request_id_var

SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "same-origin",
    "X-XSS-Protection": "0",
    "Content-Security-Policy": "default-src 'self'",
}


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Assign a request id and expose it via the context var."""

    async def dispatch(self, request: Request, call_next):
        request_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:16]
        request_id_var.set(request_id)
        try:
            return await call_next(request)
        finally:
            request_id_var.set(None)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    """Attach conservative security headers to every response."""

    async def dispatch(self, request: Request, call_next):
        response = await call_next(request)
        for header, value in SECURITY_HEADERS.items():
            response.headers.setdefault(header, value)
        return response


class BodyLimitMiddleware(BaseHTTPMiddleware):
    """Reject requests whose body exceeds the configured limit."""

    async def dispatch(self, request: Request, call_next):
        if request.method in ("POST", "PUT", "PATCH"):
            content_length = request.headers.get("content-length")
            if content_length is not None:
                try:
                    if int(content_length) > settings.MAX_REQUEST_BODY_BYTES:
                        raise HTTPException(status_code=413, detail="Request body too large")
                except ValueError:
                    pass
        return await call_next(request)


class RateLimiter:
    """Minimal in-memory sliding-window rate limiter keyed by client key.

    The window is fixed-length (per-minute). This is adequate for a single-node
    demo; multi-node deployments need a shared store.
    """

    def __init__(self, max_requests: int, window_seconds: int = 60):
        self.max_requests = max_requests
        self.window_seconds = window_seconds
        self._hits: dict[str, Deque[float]] = defaultdict(deque)

    def _key(self, request: Request) -> str:
        client = request.client.host if request.client else "unknown"
        return f"{client}:{request.url.path}"

    def allow(self, request: Request) -> bool:
        key = self._key(request)
        now = time.monotonic()
        queue = self._hits[key]
        # Drop timestamps outside the window.
        while queue and now - queue[0] >= self.window_seconds:
            queue.popleft()
        if len(queue) >= self.max_requests:
            return False
        queue.append(now)
        return True


_login_limiter = RateLimiter(settings.LOGIN_RATE_LIMIT_PER_MINUTE)
_webhook_limiter = RateLimiter(settings.WEBHOOK_RATE_LIMIT_PER_MINUTE)


def check_login_rate_limit(request: Request) -> None:
    if not _login_limiter.allow(request):
        raise HTTPException(status_code=429, detail="Too many login attempts, try later")


def check_webhook_rate_limit(request: Request) -> None:
    if not _webhook_limiter.allow(request):
        raise HTTPException(status_code=429, detail="Too many webhook operations, try later")


# Bare callable used as a FastAPI dependency.
def login_rate_limit(request: Request) -> None:
    check_login_rate_limit(request)


def webhook_rate_limit(request: Request) -> None:
    check_webhook_rate_limit(request)
