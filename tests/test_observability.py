import json

from webfront.observability import JsonLogFormatter, RED_METRIC_NAMES, USE_METRIC_NAMES, trace_id_from_headers


def test_traceparent_propagation_and_invalid_header_fallback() -> None:
    trace = "0123456789abcdef0123456789abcdef"
    assert trace_id_from_headers([(b"traceparent", f"00-{trace}-0123456789abcdef-01".encode())]) == trace
    generated = trace_id_from_headers([(b"traceparent", b"invalid")])
    assert len(generated) == 32


def test_json_log_formatter_excludes_sensitive_payload() -> None:
    import logging

    record = logging.LogRecord("test", logging.INFO, __file__, 1, "request complete", (), None)
    payload = json.loads(JsonLogFormatter().format(record))
    assert set(payload) == {"timestamp", "level", "service", "trace_id", "user_id", "message"}
    assert "password" not in json.dumps(payload)


def test_json_log_formatter_redacts_tokens_and_passwords() -> None:
    import logging

    record = logging.LogRecord(
        "test", logging.INFO, __file__, 1,
        "authorization=Bearer secret-token password=hunter2",
        (), None,
    )
    rendered = JsonLogFormatter().format(record)
    assert "secret-token" not in rendered
    assert "hunter2" not in rendered
    assert "[REDACTED]" in rendered


def test_trace_id_is_returned_in_response_header_and_log_line() -> None:
    from fastapi import FastAPI
    from fastapi.testclient import TestClient

    from webfront.observability import TraceContextMiddleware, trace_id_var

    app = FastAPI()

    @app.get("/probe")
    async def probe() -> dict[str, str]:
        return {"trace_id": trace_id_var.get() or ""}

    app.add_middleware(TraceContextMiddleware)
    trace = "0123456789abcdef0123456789abcdef"
    response = TestClient(app).get("/probe", headers={"traceparent": f"00-{trace}-0123456789abcdef-01"})
    assert response.headers["x-trace-id"] == trace
    assert response.json() == {"trace_id": trace}

    import logging

    record = logging.LogRecord("test", logging.INFO, __file__, 1, "request complete", (), None)
    token = trace_id_var.set(trace)
    try:
        assert json.loads(JsonLogFormatter().format(record))["trace_id"] == trace
    finally:
        trace_id_var.reset(token)


def test_otel_metric_names_cover_red_and_use_signals() -> None:
    assert RED_METRIC_NAMES == {
        "requests": "qazcord_http_server_requests_total",
        "errors": "qazcord_http_server_errors_total",
        "duration": "qazcord_http_server_request_duration_ms",
    }
    assert USE_METRIC_NAMES == {
        "cpu": "qazcord_process_cpu_seconds_total",
        "memory": "qazcord_process_memory_bytes",
    }


def test_sqlalchemy_query_spans_exclude_bound_parameters() -> None:
    import asyncio

    from opentelemetry.instrumentation.sqlalchemy import SQLAlchemyInstrumentor
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import SimpleSpanProcessor
    from opentelemetry.sdk.trace.export.in_memory_span_exporter import InMemorySpanExporter
    from sqlalchemy import text
    from sqlalchemy.ext.asyncio import create_async_engine

    async def run_query() -> list[object]:
        async_engine = create_async_engine("sqlite+aiosqlite://")
        exporter = InMemorySpanExporter()
        provider = TracerProvider()
        provider.add_span_processor(SimpleSpanProcessor(exporter))
        SQLAlchemyInstrumentor().instrument(engine=async_engine.sync_engine, tracer_provider=provider)
        try:
            async with async_engine.connect() as connection:
                await connection.execute(text("SELECT :secret").bindparams(secret="must-not-export"))
        finally:
            SQLAlchemyInstrumentor().uninstrument(engine=async_engine.sync_engine)
            await async_engine.dispose()
        return list(exporter.get_finished_spans())

    spans = asyncio.run(run_query())
    db_spans = [span for span in spans if span.attributes.get("db.system")]
    assert db_spans
    assert any("SELECT" in span.name.upper() for span in db_spans)
    assert "must-not-export" not in repr([(span.name, dict(span.attributes)) for span in db_spans])
