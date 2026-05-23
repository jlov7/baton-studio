from __future__ import annotations

import base64
import binascii
import logging
import time
import uuid
from collections.abc import Awaitable, Callable

from fastapi import WebSocket, WebSocketException, status
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse, Response

from baton_substrate.api.observability import (
    format_traceparent,
    parse_traceparent,
    runtime_metrics,
    trace_span,
)
from baton_substrate.config import settings

logger = logging.getLogger("baton_substrate.api")

PUBLIC_PATHS = {
    "/health",
    "/ready",
    "/docs",
    "/openapi.json",
    "/redoc",
}

ROLE_RANK = {"reader": 0, "operator": 1, "admin": 2}
AUTH_SUBPROTOCOL = "baton.auth"
TOKEN_SUBPROTOCOL_PREFIX = "baton.token."


def _is_production() -> bool:
    return settings.environment == "production"


def _configured_key_roles() -> dict[str, str]:
    key_roles: dict[str, str] = {}
    if settings.api_key:
        key_roles[settings.api_key] = "admin"
    for item in settings.api_keys.split(","):
        item = item.strip()
        if not item:
            continue
        token, separator, role = item.partition(":")
        normalized_role = role.strip().lower() if separator else "admin"
        if normalized_role not in ROLE_RANK:
            logger.warning("invalid_api_key_role", extra={"role": normalized_role})
            continue
        if token.strip():
            key_roles[token.strip()] = normalized_role
    return key_roles


def _auth_role(authorization: str | None) -> str | None:
    if not _is_production():
        return "admin"
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer":
        return None
    return _configured_key_roles().get(token)


def _has_role(role: str | None, required_role: str) -> bool:
    if role is None:
        return False
    return ROLE_RANK[role] >= ROLE_RANK[required_role]


def _required_role(method: str, path: str) -> str:
    if method in {"GET", "HEAD", "OPTIONS"}:
        return "reader"
    if path == "/missions/import":
        return "admin"
    return "operator"


def auth_ready() -> bool:
    return not _is_production() or bool(_configured_key_roles())


def _websocket_protocols(raw_header: str | None) -> list[str]:
    return [part.strip() for part in (raw_header or "").split(",") if part.strip()]


def _token_from_subprotocol(raw_header: str | None) -> str | None:
    for protocol in _websocket_protocols(raw_header):
        if not protocol.startswith(TOKEN_SUBPROTOCOL_PREFIX):
            continue
        encoded = protocol.removeprefix(TOKEN_SUBPROTOCOL_PREFIX)
        padded = encoded + ("=" * (-len(encoded) % 4))
        try:
            return base64.urlsafe_b64decode(padded.encode("ascii")).decode("utf-8")
        except (binascii.Error, UnicodeDecodeError):
            return None
    return None


class RequestIdMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        request_id = request.headers.get("x-request-id") or f"req_{uuid.uuid4().hex[:12]}"
        request.state.request_id = request_id
        started = time.perf_counter()
        incoming_trace = parse_traceparent(request.headers.get("traceparent"))
        trace_id = incoming_trace[0] if incoming_trace else None
        parent_span_id = incoming_trace[1] if incoming_trace else None
        with trace_span(
            "http.request",
            kind="server",
            trace_id=trace_id,
            parent_span_id=parent_span_id,
        ) as active_span:
            request.state.trace_id = active_span.trace_id
            request.state.span_id = active_span.span_id
            response = await call_next(request)
        response.headers["x-request-id"] = request_id
        response.headers["x-trace-id"] = active_span.trace_id
        response.headers["traceparent"] = format_traceparent(
            active_span.trace_id,
            active_span.span_id,
        )
        duration_ms = round((time.perf_counter() - started) * 1000, 2)
        runtime_metrics.record_request(
            method=request.method,
            path=request.url.path,
            status_code=response.status_code,
            duration_ms=duration_ms,
        )
        logger.info(
            "request",
            extra={
                "request_id": request_id,
                "trace_id": active_span.trace_id,
                "span_id": active_span.span_id,
                "method": request.method,
                "path": request.url.path,
                "status_code": response.status_code,
                "duration_ms": duration_ms,
            },
        )
        return response


class ApiKeyAuthMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        if (
            request.method == "OPTIONS"
            or request.url.path in PUBLIC_PATHS
            or request.url.path.startswith("/docs/")
        ):
            return await call_next(request)

        if not _is_production():
            return await call_next(request)

        if not _configured_key_roles():
            return JSONResponse(
                status_code=503,
                content={
                    "detail": "BATON_API_KEY or BATON_API_KEYS is required in production mode"
                },
            )

        role = _auth_role(request.headers.get("authorization"))
        if role is None:
            return JSONResponse(status_code=401, content={"detail": "Unauthorized"})
        required_role = _required_role(request.method, request.url.path)
        if not _has_role(role, required_role):
            return JSONResponse(
                status_code=403,
                content={"detail": f"Requires {required_role} role"},
            )

        return await call_next(request)


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
    async def dispatch(
        self,
        request: Request,
        call_next: Callable[[Request], Awaitable[Response]],
    ) -> Response:
        response = await call_next(request)
        response.headers.setdefault("x-content-type-options", "nosniff")
        response.headers.setdefault("referrer-policy", "no-referrer")
        response.headers.setdefault("x-frame-options", "DENY")
        if settings.environment == "production":
            response.headers.setdefault(
                "strict-transport-security",
                "max-age=31536000; includeSubDomains",
            )
        return response


async def authorize_websocket(websocket: WebSocket) -> str | None:
    if not _is_production():
        return None
    protocols = _websocket_protocols(websocket.headers.get("sec-websocket-protocol"))
    protocol_token = _token_from_subprotocol(websocket.headers.get("sec-websocket-protocol"))
    if protocol_token and _has_role(_configured_key_roles().get(protocol_token), "reader"):
        return AUTH_SUBPROTOCOL if AUTH_SUBPROTOCOL in protocols else None
    authorization = websocket.headers.get("authorization")
    token = websocket.query_params.get("token")
    if token and _has_role(_configured_key_roles().get(token), "reader"):
        logger.warning(
            "websocket_query_token_used",
            extra={"path": websocket.url.path},
        )
        return None
    if _has_role(_auth_role(authorization), "reader"):
        return None
    raise WebSocketException(code=status.WS_1008_POLICY_VIOLATION, reason="Unauthorized")
