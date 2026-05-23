from __future__ import annotations

from collections.abc import AsyncGenerator, Awaitable, Callable, Generator
from contextlib import asynccontextmanager, contextmanager
from contextvars import ContextVar
from collections import defaultdict, deque
from dataclasses import dataclass
from functools import wraps
import secrets
from threading import Lock
import time
from typing import ParamSpec, TypeVar


@dataclass(frozen=True)
class RequestSample:
    method: str
    path: str
    status_code: int
    duration_ms: float


@dataclass(frozen=True)
class SpanSample:
    trace_id: str
    span_id: str
    parent_span_id: str | None
    name: str
    kind: str
    status: str
    duration_ms: float


@dataclass(frozen=True)
class ActiveSpan:
    trace_id: str
    span_id: str
    parent_span_id: str | None
    name: str
    kind: str


class RuntimeMetrics:
    def __init__(self) -> None:
        self._lock = Lock()
        self._request_counts: dict[tuple[str, str, int], int] = defaultdict(int)
        self._request_duration_ms: dict[tuple[str, str], float] = defaultdict(float)
        self._span_counts: dict[tuple[str, str, str], int] = defaultdict(int)
        self._span_duration_ms: dict[tuple[str, str, str], float] = defaultdict(float)
        self._recent: deque[RequestSample] = deque(maxlen=200)
        self._recent_spans: deque[SpanSample] = deque(maxlen=500)

    def record_request(
        self,
        *,
        method: str,
        path: str,
        status_code: int,
        duration_ms: float,
    ) -> None:
        route = _normalize_path(path)
        with self._lock:
            self._request_counts[(method, route, status_code)] += 1
            self._request_duration_ms[(method, route)] += duration_ms
            self._recent.append(
                RequestSample(
                    method=method,
                    path=route,
                    status_code=status_code,
                    duration_ms=duration_ms,
                )
            )

    def record_span(
        self,
        *,
        trace_id: str,
        span_id: str,
        parent_span_id: str | None,
        name: str,
        kind: str,
        status: str,
        duration_ms: float,
    ) -> None:
        with self._lock:
            self._span_counts[(name, kind, status)] += 1
            self._span_duration_ms[(name, kind, status)] += duration_ms
            self._recent_spans.append(
                SpanSample(
                    trace_id=trace_id,
                    span_id=span_id,
                    parent_span_id=parent_span_id,
                    name=name,
                    kind=kind,
                    status=status,
                    duration_ms=duration_ms,
                )
            )

    def render_prometheus(self) -> str:
        with self._lock:
            request_counts = dict(self._request_counts)
            request_durations = dict(self._request_duration_ms)
            span_counts = dict(self._span_counts)
            span_durations = dict(self._span_duration_ms)
            recent = list(self._recent)
            recent_spans = list(self._recent_spans)

        lines = [
            "# HELP baton_http_requests_total Total HTTP requests by method, route, and status.",
            "# TYPE baton_http_requests_total counter",
        ]
        for (method, route, status_code), count in sorted(request_counts.items()):
            lines.append(
                "baton_http_requests_total"
                f'{{method="{method}",route="{route}",status="{status_code}"}} {count}'
            )

        lines.extend(
            [
                "# HELP baton_http_request_duration_ms_total Total HTTP request duration in ms.",
                "# TYPE baton_http_request_duration_ms_total counter",
            ]
        )
        for (method, route), total in sorted(request_durations.items()):
            lines.append(
                "baton_http_request_duration_ms_total"
                f'{{method="{method}",route="{route}"}} {total:.3f}'
            )

        lines.extend(
            [
                "# HELP baton_recent_requests Current number of retained recent request samples.",
                "# TYPE baton_recent_requests gauge",
                f"baton_recent_requests {len(recent)}",
            ]
        )

        lines.extend(
            [
                "# HELP baton_spans_total Total recorded spans by name, kind, and status.",
                "# TYPE baton_spans_total counter",
            ]
        )
        for (name, kind, span_status), count in sorted(span_counts.items()):
            lines.append(
                "baton_spans_total"
                f'{{name="{_label(name)}",kind="{_label(kind)}",status="{_label(span_status)}"}} {count}'
            )

        lines.extend(
            [
                "# HELP baton_span_duration_ms_total Total recorded span duration in ms.",
                "# TYPE baton_span_duration_ms_total counter",
            ]
        )
        for (name, kind, span_status), total in sorted(span_durations.items()):
            lines.append(
                "baton_span_duration_ms_total"
                f'{{name="{_label(name)}",kind="{_label(kind)}",status="{_label(span_status)}"}} {total:.3f}'
            )

        lines.extend(
            [
                "# HELP baton_recent_spans Current number of retained recent span samples.",
                "# TYPE baton_recent_spans gauge",
                f"baton_recent_spans {len(recent_spans)}",
            ]
        )
        return "\n".join(lines) + "\n"


def _normalize_path(path: str) -> str:
    parts = path.strip("/").split("/")
    if not parts or parts == [""]:
        return "/"
    normalized: list[str] = []
    for part in parts:
        if part.startswith(("mis_", "evt_", "prop_", "edg_")):
            normalized.append("{id}")
        elif ":" in part:
            normalized.append("{actor_id}")
        else:
            normalized.append(part)
    return "/" + "/".join(normalized)


def _label(value: str) -> str:
    return value.replace("\\", "\\\\").replace('"', '\\"').replace("\n", "\\n")


runtime_metrics = RuntimeMetrics()

_trace_id_var: ContextVar[str | None] = ContextVar("baton_trace_id", default=None)
_span_id_var: ContextVar[str | None] = ContextVar("baton_span_id", default=None)

P = ParamSpec("P")
R = TypeVar("R")


def _new_trace_id() -> str:
    return secrets.token_hex(16)


def _new_span_id() -> str:
    return secrets.token_hex(8)


def current_trace_id() -> str | None:
    return _trace_id_var.get()


def parse_traceparent(value: str | None) -> tuple[str, str] | None:
    if not value:
        return None
    parts = value.strip().split("-")
    if len(parts) != 4:
        return None
    version, trace_id, span_id, _flags = parts
    if version == "ff":
        return None
    if len(trace_id) != 32 or len(span_id) != 16:
        return None
    if trace_id == "0" * 32 or span_id == "0" * 16:
        return None
    try:
        int(trace_id, 16)
        int(span_id, 16)
    except ValueError:
        return None
    return trace_id.lower(), span_id.lower()


def format_traceparent(trace_id: str, span_id: str) -> str:
    return f"00-{trace_id}-{span_id}-01"


@contextmanager
def trace_span(
    name: str,
    *,
    kind: str = "internal",
    trace_id: str | None = None,
    parent_span_id: str | None = None,
) -> Generator[ActiveSpan, None, None]:
    active_trace_id = trace_id or _trace_id_var.get() or _new_trace_id()
    active_parent_span_id = parent_span_id if parent_span_id is not None else _span_id_var.get()
    span_id = _new_span_id()
    trace_token = _trace_id_var.set(active_trace_id)
    span_token = _span_id_var.set(span_id)
    status = "ok"
    started = time.perf_counter()
    try:
        yield ActiveSpan(
            trace_id=active_trace_id,
            span_id=span_id,
            parent_span_id=active_parent_span_id,
            name=name,
            kind=kind,
        )
    except Exception:
        status = "error"
        raise
    finally:
        duration_ms = round((time.perf_counter() - started) * 1000, 3)
        runtime_metrics.record_span(
            trace_id=active_trace_id,
            span_id=span_id,
            parent_span_id=active_parent_span_id,
            name=name,
            kind=kind,
            status=status,
            duration_ms=duration_ms,
        )
        _span_id_var.reset(span_token)
        _trace_id_var.reset(trace_token)


@asynccontextmanager
async def async_trace_span(
    name: str,
    *,
    kind: str = "internal",
) -> AsyncGenerator[ActiveSpan, None]:
    with trace_span(name, kind=kind) as active_span:
        yield active_span


def traced_async(
    name: str,
    *,
    kind: str = "service",
) -> Callable[[Callable[P, Awaitable[R]]], Callable[P, Awaitable[R]]]:
    def decorator(func: Callable[P, Awaitable[R]]) -> Callable[P, Awaitable[R]]:
        @wraps(func)
        async def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            async with async_trace_span(name, kind=kind):
                return await func(*args, **kwargs)

        return wrapper

    return decorator
