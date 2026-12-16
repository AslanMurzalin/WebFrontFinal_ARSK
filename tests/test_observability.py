import json

from webfront.observability import JsonLogFormatter, trace_id_from_headers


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
