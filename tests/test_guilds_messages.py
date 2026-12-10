import asyncio
from collections.abc import AsyncGenerator
from uuid import uuid4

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


def _register(client: TestClient, email: str, username: str) -> str:
    resp = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "username": username,
            "display_name": username,
            "password": "supersecretpassword",
        },
    )
    assert resp.status_code == 201
    return resp.json()["access_token"]


def test_guild_invite_rbac_and_idempotent_messages(client: TestClient) -> None:
    owner_token = _register(client, "owner@example.kz", "owner_user")
    member_token = _register(client, "member@example.kz", "member_user")
    extra_token = _register(client, "extra@example.kz", "extra_user")

    # Owner creates guild -> gets #general + Lounge
    g = client.post(
        "/api/v1/guilds",
        json={"name": "KZ Squad"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert g.status_code == 201
    guild_id = g.json()["id"]

    chans = client.get(
        f"/api/v1/guilds/{guild_id}/channels",
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert chans.status_code == 200
    assert [c["name"] for c in chans.json()] == ["general", "Lounge"]
    general_id = chans.json()[0]["id"]

    # Owner creates single-use invite
    inv = client.post(
        f"/api/v1/guilds/{guild_id}/invites",
        json={"max_uses": 1},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert inv.status_code == 201
    code = inv.json()["code"]

    # Member joins -> 200; extra user gets 410 Gone
    assert client.post(f"/api/v1/invites/{code}/join", headers={"Authorization": f"Bearer {member_token}"}).status_code == 200
    assert client.post(f"/api/v1/invites/{code}/join", headers={"Authorization": f"Bearer {extra_token}"}).status_code == 410

    # Member cannot create channel -> 403 Forbidden
    forbidden = client.post(
        f"/api/v1/guilds/{guild_id}/channels",
        json={"name": "secret", "type": "TEXT"},
        headers={"Authorization": f"Bearer {member_token}"},
    )
    assert forbidden.status_code == 403

    # Idempotent message send with client_nonce
    nonce = str(uuid4())
    m1 = client.post(
        f"/api/v1/channels/{general_id}/messages",
        json={"client_nonce": nonce, "content": "hello world"},
        headers={"Authorization": f"Bearer {member_token}"},
    )
    m2 = client.post(
        f"/api/v1/channels/{general_id}/messages",
        json={"client_nonce": nonce, "content": "hello world"},
        headers={"Authorization": f"Bearer {member_token}"},
    )
    assert m1.status_code == 201
    assert m2.status_code == 201
    assert m1.json()["id"] == m2.json()["id"]
    assert m1.json()["seq"] == 1

    # Second message + after_seq backfill
    m3 = client.post(
        f"/api/v1/channels/{general_id}/messages",
        json={"client_nonce": str(uuid4()), "content": "second msg"},
        headers={"Authorization": f"Bearer {owner_token}"},
    )
    assert m3.status_code == 201
    assert m3.json()["seq"] == 2

    backfill = client.get(
        f"/api/v1/channels/{general_id}/messages?after_seq=1",
        headers={"Authorization": f"Bearer {member_token}"},
    )
    assert backfill.status_code == 200
    assert [m["seq"] for m in backfill.json()] == [2]
