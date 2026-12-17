"""Trace-context and metrics primitives with an optional OTel collector boundary."""

from contextvars import ContextVar
import json
import logging
import re
import socket
import tracemalloc
import time
from uuid import uuid4

from starlette.types import ASGIApp, Message, Receive, Scope, Send

try:
    import resource as _resource
except ImportError:  # pragma: no cover - Windows development hosts
    _resource = None

trace_id_var: ContextVar[str | None] = ContextVar("trace_id", default=None)
user_id_var: ContextVar[str | None] = ContextVar("user_id", default=None)
metrics_state = {"requests": 0, "errors": 0, "duration_ms": 0.0}
_SENSITIVE_RE = re.compile(r"(?i)(authorization|token|password|secret|api[_-]?key)([=:]\s*)(?:Bearer\s+)?([^\s,;]+)")
RED_METRIC_NAMES = {
    "requests": "qazcord_http_server_requests_total",
    "errors": "qazcord_http_server_errors_total",
    "duration": "qazcord_http_server_request_duration_ms",
}
USE_METRIC_NAMES = {
    "cpu": "qazcord_process_cpu_seconds_total",
    "memory": "qazcord_process_memory_bytes",
}
_otel_request_counter = None
_otel_error_counter = None
_otel_duration_histogram = None
_otel_cpu_counter = None
_otel_memory_gauge = None
_process_cpu_last = time.process_time()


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


class RedactionFilter(logging.Filter):
    """Redact credentials before either stdout or OTLP log export sees a record."""

    def filter(self, record: logging.LogRecord) -> bool:
        record.msg = _SENSITIVE_RE.sub(r"\1\2[REDACTED]", record.getMessage())
        record.args = ()
        return True


class OTelLogHandler(logging.Handler):
    """Bridge redacted stdlib records into the OpenTelemetry log provider."""

    def __init__(self, logger_provider) -> None:
        super().__init__()
        self._logger = logger_provider.get_logger("webfront")

    def emit(self, record: logging.LogRecord) -> None:
        try:
            message = _SENSITIVE_RE.sub(r"\1\2[REDACTED]", record.getMessage())
            attributes = {}
            user_id = getattr(record, "user_id", None) or user_id_var.get()
            if user_id:
                attributes["user_id"] = user_id
            self._logger.emit(
                severity_text=record.levelname,
                body=message,
                attributes=attributes,
                exception=record.exc_info[1] if record.exc_info else None,
            )
        except Exception:
            self.handleError(record)


def configure_json_logging() -> None:
    """Install redacted JSON logs for application-owned loggers."""
    logger = logging.getLogger("webfront")
    if logger.handlers:
        for handler in logger.handlers:
            handler.setFormatter(JsonLogFormatter())
            handler.addFilter(RedactionFilter())
    else:
        handler = logging.StreamHandler()
        handler.setFormatter(JsonLogFormatter())
        handler.addFilter(RedactionFilter())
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
            status_code = 500
            raise
        finally:
            duration_ms = (time.perf_counter() - started) * 1000
            metrics_state["duration_ms"] += duration_ms
            if status_code >= 500:
                metrics_state["errors"] += 1
            _record_http_metrics(status_code, duration_ms)
            trace_id_var.reset(token)


def _record_http_metrics(status_code: int, duration_ms: float) -> None:
    if _otel_request_counter is None:
        return
    attributes = {"http.response.status_code": str(status_code)}
    _otel_request_counter.add(1, attributes)
    _otel_duration_histogram.record(duration_ms, attributes)
    if status_code >= 500:
        _otel_error_counter.add(1, attributes)
    global _process_cpu_last
    current_cpu = time.process_time()
    _otel_cpu_counter.add(max(current_cpu - _process_cpu_last, 0.0))
    _process_cpu_last = current_cpu


def configure_otel(
    app: ASGIApp,
    endpoint: str,
    service_name: str = "webfront",
    db_engine: object | None = None,
) -> object | None:
    """Configure OTLP traces, metrics, logs, and dependency instrumentation."""
    if not endpoint:
        return None
    from opentelemetry import metrics, trace
    from opentelemetry.metrics import Observation
    from opentelemetry.exporter.otlp.proto.http.trace_exporter import OTLPSpanExporter
    from opentelemetry.exporter.otlp.proto.http._log_exporter import OTLPLogExporter
    from opentelemetry.exporter.otlp.proto.http.metric_exporter import OTLPMetricExporter
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.httpx import HTTPXClientInstrumentor
    from opentelemetry.instrumentation.redis import RedisInstrumentor
    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
    from opentelemetry.sdk.resources import Resource
    from opentelemetry.sdk.logs import LoggerProvider
    from opentelemetry.sdk.logs.export import BatchLogRecordProcessor
    from opentelemetry.sdk.metrics import MeterProvider
    from opentelemetry.sdk.metrics.export import PeriodicExportingMetricReader
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor

    normalized = endpoint.rstrip("/")
    if not normalized.endswith("/v1/traces"):
        normalized = f"{normalized}/v1/traces"
    provider = TracerProvider(resource=Resource.create({"service.name": service_name}))
    provider.add_span_processor(BatchSpanProcessor(OTLPSpanExporter(endpoint=normalized)))
    trace.set_tracer_provider(provider)

    resource_attrs = Resource.create({"service.name": service_name, "service.instance.id": socket.gethostname()})
    metric_reader = PeriodicExportingMetricReader(
        OTLPMetricExporter(endpoint=normalized.replace("/v1/traces", "/v1/metrics")),
        export_interval_millis=15_000,
    )
    meter_provider = MeterProvider(resource=resource_attrs, metric_readers=[metric_reader])
    metrics.set_meter_provider(meter_provider)
    meter = metrics.get_meter(service_name)
    global _otel_request_counter, _otel_error_counter, _otel_duration_histogram, _otel_cpu_counter, _otel_memory_gauge
    _otel_request_counter = meter.create_counter(RED_METRIC_NAMES["requests"], unit="{request}")
    _otel_error_counter = meter.create_counter(RED_METRIC_NAMES["errors"], unit="{error}")
    _otel_duration_histogram = meter.create_histogram(RED_METRIC_NAMES["duration"], unit="ms")
    _otel_cpu_counter = meter.create_counter(USE_METRIC_NAMES["cpu"], unit="s")

    def memory_observation(_options):
        if _resource is not None:
            usage = _resource.getrusage(_resource.RUSAGE_SELF).ru_maxrss
            # Linux reports KiB; macOS reports bytes. The container is Linux.
            yield Observation(usage * 1024)
        else:
            yield Observation(tracemalloc.get_traced_memory()[0])

    _otel_memory_gauge = meter.create_observable_gauge(
        USE_METRIC_NAMES["memory"], callbacks=[memory_observation], unit="By"
    )
    tracemalloc.start()

    logger_provider = LoggerProvider(resource=resource_attrs)
    logger_provider.add_log_record_processor(
        BatchLogRecordProcessor(OTLPLogExporter(endpoint=normalized.replace("/v1/traces", "/v1/logs")))
    )
    otel_handler = OTelLogHandler(logger_provider)
    otel_handler.setLevel(logging.INFO)
    otel_handler.addFilter(RedactionFilter())
    logging.getLogger("webfront").addHandler(otel_handler)
    FastAPIInstrumentor.instrument_app(app, tracer_provider=provider)
    if db_engine is not None:
        SQLAlchemyInstrumentor().instrument(engine=db_engine, tracer_provider=provider)
    else:
        SQLAlchemyInstrumentor().instrument(tracer_provider=provider)
    RedisInstrumentor().instrument()
    HTTPXClientInstrumentor().instrument()
    return provider, meter_provider, logger_provider
