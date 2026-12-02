"""ASGI middleware that gives every request an ID and writes one access-log line per request or WebSocket session."""

from __future__ import annotations

import logging
import re
import time
import uuid

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from utils.logging_config import ACCESS_LOGGER, SECURITY_LOGGER, bind_request, sanitize

access_logger = logging.getLogger(ACCESS_LOGGER)
security_logger = logging.getLogger(SECURITY_LOGGER)

# An upstream proxy's request ID is reused only when it looks like an ID, so it cannot smuggle text into the logs.
_INCOMING_ID = re.compile(r"^[A-Za-z0-9._-]{8,64}$")
_QUIET_PATHS = {"/api/health"}


def _header(scope: Scope, name: bytes) -> str:
    for key, value in scope.get("headers", []):
        if key == name:
            return value.decode("latin-1")
    return ""


class RequestLoggingMiddleware:
    def __init__(self, app: ASGIApp):
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in {"http", "websocket"}:
            await self.app(scope, receive, send)
            return

        incoming = _header(scope, b"x-request-id")
        request_id = incoming if _INCOMING_ID.match(incoming) else uuid.uuid4().hex
        context = bind_request(request_id)
        client = scope.get("client")
        address = client[0] if client else "-"
        method = scope.get("method", "WS")
        # Only the path is logged: query strings can carry personal data.
        path = sanitize(scope.get("path", ""), limit=300)
        started = time.perf_counter()
        status = {"code": 0, "bytes": 0}

        async def send_with_id(message: Message) -> None:
            if message["type"] == "http.response.start":
                status["code"] = message["status"]
                message.setdefault("headers", [])
                message["headers"] = [*message["headers"], (b"x-request-id", request_id.encode())]
            elif message["type"] == "http.response.body":
                status["bytes"] += len(message.get("body", b""))
            elif message["type"] == "websocket.accept":
                status["code"] = 101
            elif message["type"] == "websocket.close" and not status["code"]:
                status["code"] = 403
            await send(message)

        try:
            await self.app(scope, receive, send_with_id)
        except Exception:
            status["code"] = 500
            raise
        finally:
            elapsed_ms = (time.perf_counter() - started) * 1000
            code = status["code"]
            level = logging.ERROR if code >= 500 else logging.WARNING if code >= 400 else logging.INFO
            if path in _QUIET_PATHS and code < 400:
                level = logging.DEBUG
            access_logger.log(
                level,
                '%s %s %s %s %.1fms %sB ip=%s ua="%s"',
                scope["type"].upper(),
                method,
                path,
                code,
                elapsed_ms,
                status["bytes"],
                address,
                sanitize(_header(scope, b"user-agent"), limit=200),
            )
            if code in {401, 403, 429}:
                security_logger.warning(
                    "Request refused with %s: %s %s from %s (user=%s)", code, method, path, address, context["user"]
                )
