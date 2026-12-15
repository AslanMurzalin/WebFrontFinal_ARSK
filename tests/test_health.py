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


def test_readyz_ok_and_degraded_without_creating_new_clients(monkeypatch) -> None:
    from contextlib import asynccontextmanager
    import webfront.main as main_mod

    class FakeConn:
        def __init__(self, should_fail: bool = False) -> None:
            self.should_fail = should_fail
            self.queries: list[str] = []

        async def execute(self, stmt) -> None:
            if self.should_fail:
                raise RuntimeError("db down")
            self.queries.append(str(stmt))

    class FakeEngine:
        def __init__(self, should_fail: bool = False) -> None:
            self.should_fail = should_fail
            self.connect_calls = 0

        @asynccontextmanager
        async def connect(self):
            self.connect_calls += 1
            yield FakeConn(should_fail=self.should_fail)

    class FakeRedis:
        def __init__(self, should_fail: bool = False) -> None:
            self.should_fail = should_fail
            self.pings = 0
            self.closed = False

        async def ping(self) -> bool:
            self.pings += 1
            if self.should_fail:
                raise RuntimeError("redis down")
            return True

        async def aclose(self) -> None:
            self.closed = True

    fake_engine = FakeEngine()
    fake_redis = FakeRedis()
    monkeypatch.setattr(main_mod, "engine", fake_engine)
    app.state.rate_limit_redis = fake_redis
    try:
        client = TestClient(app)
        ok = client.get("/api/v1/readyz")
        assert ok.status_code == 200
        assert ok.json() == {"status": "ok"}
        assert fake_engine.connect_calls == 1
        assert fake_redis.pings == 1
        assert fake_redis.closed is False

        fake_redis.should_fail = True
        degraded_redis = client.get("/api/v1/readyz")
        assert degraded_redis.status_code == 503
        assert degraded_redis.json() == {"status": "degraded"}

        fake_redis.should_fail = False
        fake_engine.should_fail = True
        degraded_db = client.get("/api/v1/readyz")
        assert degraded_db.status_code == 503
        assert degraded_db.json() == {"status": "degraded"}

        app.state.rate_limit_redis = None
        monkeypatch.setattr(main_mod.broadcaster, "_redis", None)
        no_redis = client.get("/api/v1/readyz")
        assert no_redis.status_code == 503
        assert no_redis.json() == {"status": "degraded"}
    finally:
        app.state.rate_limit_redis = None


def test_cors_allows_configured_kz_origins_and_rejects_untrusted_and_wildcard() -> None:
    import pytest
    from fastapi import FastAPI
    from webfront.config import Settings
    from webfront.main import configure_cors

    kz_settings = Settings(cors_origins="https://app.qazcord.kz, https://dev.qazcord.kz")
    test_app = FastAPI()

    @test_app.get("/ping")
    async def ping() -> dict[str, str]:
        return {"ok": "1"}

    configure_cors(test_app, kz_settings.parsed_cors_origins())
    client = TestClient(test_app)

    allowed = client.options(
        "/ping",
        headers={
            "Origin": "https://app.qazcord.kz",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert allowed.status_code == 200
    assert allowed.headers["access-control-allow-origin"] == "https://app.qazcord.kz"

    rejected = client.options(
        "/ping",
        headers={
            "Origin": "https://evil.example.com",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in rejected.headers

    with pytest.raises(ValueError, match="Wildcard"):
        Settings(cors_origins="https://app.qazcord.kz,*").parsed_cors_origins()

    with pytest.raises(ValueError, match="Wildcard"):
        configure_cors(FastAPI(), ["*"])


def test_cors_local_regex_disabled_in_prod() -> None:
    from fastapi import FastAPI
    from webfront.main import configure_cors

    prod_app = FastAPI()

    @prod_app.get("/ping")
    async def ping() -> dict[str, str]:
        return {"ok": "1"}

    configure_cors(prod_app, ["https://app.qazcord.kz"], app_env="prod")
    client = TestClient(prod_app)

    localhost_req = client.options(
        "/ping",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert "access-control-allow-origin" not in localhost_req.headers

    kz_req = client.options(
        "/ping",
        headers={
            "Origin": "https://app.qazcord.kz",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert kz_req.status_code == 200
    assert kz_req.headers["access-control-allow-origin"] == "https://app.qazcord.kz"
