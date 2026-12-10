import asyncio
from collections.abc import AsyncGenerator
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from webfront.db import Base, get_db
from webfront.main import app
import webfront.ws as ws_module


@pytest.fixture()
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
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
    monkeypatch.setattr(ws_module, "SessionLocal", session_factory)
    try:
        yield TestClient(app)
    finally:
        app.dependency_overrides.clear()
        asyncio.run(engine.dispose())


def test_websocket_auth_ping_and_message_broadcast(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "ws@example.kz",
            "username": "ws_user",
            "display_name": "WS User",
            "password": "supersecretpassword",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]

    guild = client.post(
        "/api/v1/guilds",
        json={"name": "WS Guild"},
        headers={"Authorization": f"Bearer {token}"},
    )
    assert guild.status_code == 201
    guild_id = guild.json()["id"]

    channels = client.get(
        f"/api/v1/guilds/{guild_id}/channels",
        headers={"Authorization": f"Bearer {token}"},
    )
    general_id = channels.json()[0]["id"]

    with client.websocket_connect("/ws") as ws:
        ws.send_json({"op": "AUTH", "token": token})
        ready = ws.receive_json()
        assert ready["op"] == "READY"
        assert guild_id in ready["guild_ids"]

        ws.send_json({"op": "PING", "ts": 123})
        pong = ws.receive_json()
        assert pong == {"op": "PONG", "ts": 123}

        msg = client.post(
            f"/api/v1/channels/{general_id}/messages",
            json={"client_nonce": str(uuid4()), "content": "live hello"},
            headers={"Authorization": f"Bearer {token}"},
        )
        assert msg.status_code == 201

        event = ws.receive_json()
        assert event["op"] == "MESSAGE_CREATE"
        assert event["channel_id"] == general_id
        assert event["data"]["content"] == "live hello"


def test_websocket_receives_messages_after_joining_guild(client: TestClient) -> None:
    # Owner registers and creates guild + invite
    owner_token = client.post(
        "/api/v1/auth/register",
        json={"email": "o2@example.kz", "username": "owner2", "display_name": "Owner2", "password": "supersecretpassword"},
    ).json()["access_token"]
    guild_id = client.post(
        "/api/v1/guilds",
        json={"name": "Dynamic Guild"},
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()["id"]
    general_id = client.get(
        f"/api/v1/guilds/{guild_id}/channels",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()[0]["id"]
    code = client.post(
        f"/api/v1/guilds/{guild_id}/invites",
        json={},
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()["code"]

    # Joiner connects to /ws BEFORE joining the guild
    joiner_token = client.post(
        "/api/v1/auth/register",
        json={"email": "j2@example.kz", "username": "joiner2", "display_name": "Joiner2", "password": "supersecretpassword"},
    ).json()["access_token"]

    with client.websocket_connect("/ws") as ws:
        ws.send_json({"op": "AUTH", "token": joiner_token})
        ready = ws.receive_json()
        assert ready["guild_ids"] == []

        assert client.post(f"/api/v1/invites/{code}/join", headers={"Authorization": f"Bearer {joiner_token}"}).status_code == 200

        client.post(
            f"/api/v1/channels/{general_id}/messages",
            json={"client_nonce": str(uuid4()), "content": "instant without refresh"},
            headers={"Authorization": f"Bearer {owner_token}"},
        )
        event = ws.receive_json()
        assert event["op"] == "MESSAGE_CREATE"
        assert event["data"]["content"] == "instant without refresh"
