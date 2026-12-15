import asyncio
from collections.abc import AsyncGenerator

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from fastapi import FastAPI, HTTPException
from starlette.requests import Request

from webfront.db import Base, get_db
from webfront.main import app
from webfront.rate_limit import auth_rate_limit


@pytest.fixture()
def client() -> TestClient:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)

    async def init_models() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    asyncio.run(init_models())

    async def override_get_db() -> AsyncGenerator[AsyncSession, None]:
        async with session_factory() as session:
            yield session

    app.dependency_overrides[get_db] = override_get_db
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_register_login_me_refresh_and_logout(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "aslan@example.kz",
            "username": "Aslan_Dev",
            "display_name": "Aslan",
            "password": "supersecretpassword",
        },
    )
    assert reg.status_code == 201
    data = reg.json()
    assert data["user"]["username"] == "aslan_dev"
    assert "refresh_token" not in data
    refresh_cookie = client.cookies.get("qazcord_refresh")
    assert refresh_cookie
    assert "httponly" in reg.headers["set-cookie"].lower()
    access = data["access_token"]

    # Duplicate email/username returns 409
    dup = client.post(
        "/api/v1/auth/register",
        json={
            "email": "aslan@example.kz",
            "username": "aslan_dev",
            "display_name": "Aslan",
            "password": "supersecretpassword",
        },
    )
    assert dup.status_code == 409

    # /me with valid bearer token
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {access}"})
    assert me.status_code == 200
    assert me.json()["username"] == "aslan_dev"

    # Refresh rotates token; old refresh token becomes invalid
    ref = client.post("/api/v1/auth/refresh")
    assert ref.status_code == 200
    assert "refresh_token" not in ref.json()
    new_refresh = client.cookies.get("qazcord_refresh")
    assert new_refresh and new_refresh != refresh_cookie

    client.cookies.set("qazcord_refresh", refresh_cookie, path="/api/v1/auth")
    reused = client.post("/api/v1/auth/refresh")
    assert reused.status_code == 401
    client.cookies.set("qazcord_refresh", new_refresh, path="/api/v1/auth")

    # Logout revokes new refresh token
    out = client.post(
        "/api/v1/auth/logout",
        headers={"Authorization": f"Bearer {ref.json()['access_token']}"},
    )
    assert out.status_code == 204
    after_logout = client.post("/api/v1/auth/refresh")
    assert after_logout.status_code == 401


def test_auth_rate_limit_uses_shared_atomic_counter() -> None:
    class FakeRedis:
        count = 0

        async def eval(self, _script: str, _keys: int, _key: str, _window: int) -> int:
            self.count += 1
            return self.count

    test_app = FastAPI()
    test_app.state.rate_limit_redis = FakeRedis()
    request = Request(
        {
            "type": "http",
            "method": "POST",
            "path": "/",
            "headers": [],
            "client": ("127.0.0.1", 1234),
            "server": ("test", 80),
            "scheme": "http",
            "query_string": b"",
            "root_path": "",
            "http_version": "1.1",
            "app": test_app,
        }
    )
    check = auth_rate_limit("login", 2)

    async def exercise() -> None:
        await check(request)
        await check(request)
        with pytest.raises(HTTPException) as raised:
            await check(request)
        assert raised.value.status_code == 429

    asyncio.run(exercise())


def test_register_integrity_error_race_returns_409() -> None:
    from fastapi import Response
    from sqlalchemy.exc import IntegrityError
    from webfront.auth import RegisterRequest, register

    class RaceFakeSession:
        def __init__(self) -> None:
            self.rolled_back = False

        async def scalar(self, _stmt):
            return None

        def add(self, _obj) -> None:
            return None

        async def flush(self) -> None:
            raise IntegrityError("INSERT INTO users ...", {}, Exception("UNIQUE constraint failed"))

        async def commit(self) -> None:
            raise IntegrityError("INSERT INTO users ...", {}, Exception("UNIQUE constraint failed"))

        async def rollback(self) -> None:
            self.rolled_back = True

    fake_db = RaceFakeSession()
    payload = RegisterRequest(
        email="race@example.kz",
        username="race_user",
        display_name="Race User",
        password="supersecretpassword",
    )

    async def exercise() -> None:
        with pytest.raises(HTTPException) as raised:
            await register(payload=payload, response=Response(), db=fake_db, _limit=None)
        assert raised.value.status_code == 409
        assert fake_db.rolled_back is True

    asyncio.run(exercise())
