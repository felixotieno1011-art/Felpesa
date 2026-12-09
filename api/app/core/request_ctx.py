"""Per-request client info, so audit() can record it without every caller passing it."""
from contextvars import ContextVar

ip: ContextVar[str | None] = ContextVar("req_ip", default=None)
user_agent: ContextVar[str | None] = ContextVar("req_ua", default=None)


class RequestContextMiddleware:
    """Pure ASGI middleware (safe for the SSE stream, unlike BaseHTTPMiddleware)."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] == "http":
            client = scope.get("client")
            headers = dict(scope.get("headers") or [])
            ua = headers.get(b"user-agent", b"").decode("latin-1")[:200] or None
            ip.set(client[0] if client else None)
            user_agent.set(ua)
        await self.app(scope, receive, send)
