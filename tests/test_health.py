from fastapi.testclient import TestClient

from webfront.main import app


def test_healthz_returns_ok() -> None:
    client = TestClient(app)
    resp = client.get("/api/v1/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_metrics_and_cors_localhost_3001() -> None:
    client = TestClient(app)
    m = client.get("/metrics")
    assert m.status_code == 200
    assert "webfront_up 1" in m.text

    cors = client.options(
        "/api/v1/auth/register",
        headers={
            "Origin": "http://localhost:3001",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert cors.status_code == 200
    assert cors.headers["access-control-allow-origin"] == "http://localhost:3001"

    lan_cors = client.options(
        "/api/v1/auth/login",
        headers={
            "Origin": "http://192.168.10.7:3000",
            "Access-Control-Request-Method": "POST",
        },
    )
    assert lan_cors.status_code == 200
    assert lan_cors.headers["access-control-allow-origin"] == "http://192.168.10.7:3000"
