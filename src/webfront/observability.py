"""Trace-context and metrics primitives with an optional OTel collector boundary."""

from contextvars import ContextVar
import json
import logging
import re
import time
from uuid import uuid4

from starlette.types import ASGIApp, Message, Receive, Scope, Send

trace_id_var: ContextVar[str | None] = ContextVar("trace_id", default=None)
user_id_var: ContextVar[str | None] = ContextVar("user_id", default=None)
metrics_state = {"requests": 0, "errors": 0, "duration_ms": 0.0}
_SENSITIVE_RE = re.compile(r"(?i)(authorization|token|password|secret|api[_-]?key)([=:]\s*)(?:Bearer\s+)?([^\s,;]+)")


def trace_id_from_headers(headers: list[tuple[bytes, bytes]]) -> str:
    for key, value in headers:
        if key.lower() == b"traceparent":
            parts = value.decode("ascii", "ignore").split("-")
            if len(parts) == 4 and len(parts[1]) == 32 and parts[1] != "0" * 32:
                return parts[1]
    return uuid4().hex


class JsonLogFormatter(logging.Formatter):
    """Emit only operational fields; request bodies, credentials, and message content are excluded."""

    def format(self, record: logging.LogRecord) -> str:
        message = _SENSITIVE_RE.sub(r"\1\2[REDACTED]", record.getMessage())
        return json.dumps(
            {
                "timestamp": self.formatTime(record, "%Y-%m-%dT%H:%M:%S%z"),
                "level": record.levelname,
                "service": "webfront",
                "trace_id": trace_id_var.get(),
                "user_id": getattr(record, "user_id", None) or user_id_var.get(),
                "message": message,
            },
            separators=(",", ":"),
        )


def configure_json_logging() -> None:
    """Install redacted JSON logs for application-owned loggers."""
    logger = logging.getLogger("webfront")
    if logger.handlers:
        for handler in logger.handlers:
            handler.setFormatter(JsonLogFormatter())
    else:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonLogFormatter())
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False


class TraceContextMiddleware:
    """Propagate W3C trace IDs and collect route RED counters without external calls."""

    def __init__(self, app: ASGIApp) -> None:
        self.app = app

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if scope["type"] not in {"http", "websocket"}:
            await self.app(scope, receive, send)
            return
        trace_id = trace_id_from_headers(scope.get("headers", []))
        token = trace_id_var.set(trace_id)
        started = time.perf_counter()
        status_code = 500

        async def send_with_trace(message: Message) -> None:
            nonlocal status_code
            if message["type"] == "http.response.start":
                status_code = int(message["status"])
                headers = list(message.get("headers", []))
                headers.append((b"x-trace-id", trace_id.encode("ascii")))
                message = {**message, "headers": headers}
            await send(message)

        metrics_state["requests"] += 1
        try:
            await self.app(scope, receive, send_with_trace)
        except Exception:
            metrics_state["errors"] += 1
            raise
        finally:
            metrics_state["duration_ms"] += (time.perf_counter() - started) * 1000
            if status_code >= 500:
                metrics_state["errors"] += 1
            trace_id_var.reset(token)


def configure_otel(app: ASGIApp, endpoint: str, service_name: str = "webfront") -> object | None:
    """Configure OTLP tracing and auto-instrument supported dependencies when enabled."""
    if not endpoint:
        return None
    from opentelemetry import trace
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
    from opentelemetry.instrumentation.redis import RedisInstrumentor
    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    normalized = endpoint.rstrip("/")
    if not normalized.endswith("/v1/traces"):
        normalized = f"{normalized}/v1/traces"
    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=normalized)))
    trace.set_tracer_provider(provider)
    FastAPIInstrumentor.instrument_app(app, tracer_provider=provider)
    SQLAlchemyInstrumentor().instrument()
    RedisInstrumentor().instrument()
    HTTPXClientInstrumentor().instrument()
    return provider
