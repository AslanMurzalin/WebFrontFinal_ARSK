import asyncio
from collections.abc import AsyncGenerator

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from webfront.db import Base, get_db
from webfront.main import app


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
    access = data["access_token"]
    refresh = data["refresh_token"]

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
    ref = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert ref.status_code == 200
    new_refresh = ref.json()["refresh_token"]
    assert new_refresh != refresh

    reused = client.post("/api/v1/auth/refresh", json={"refresh_token": refresh})
    assert reused.status_code == 401

    # Logout revokes new refresh token
    out = client.post(
        "/api/v1/auth/logout",
        json={"refresh_token": new_refresh},
        headers={"Authorization": f"Bearer {ref.json()['access_token']}"},
    )
    assert out.status_code == 204
    after_logout = client.post("/api/v1/auth/refresh", json={"refresh_token": new_refresh})
    assert after_logout.status_code == 401
