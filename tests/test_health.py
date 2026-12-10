from fastapi.testclient import TestClient

from webfront.main import app


def test_healthz_returns_ok() -> None:
    client = TestClient(app)
    resp = client.get("/api/v1/healthz")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}
