import asyncio
from collections.abc import AsyncGenerator
import hashlib
import hmac

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from webfront.config import settings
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


def test_voice_upload_and_telegram_integrations(client: TestClient) -> None:
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "int@example.kz",
            "username": "int_user",
            "display_name": "Int User",
            "password": "supersecretpassword",
        },
    )
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    guild = client.post("/api/v1/guilds", json={"name": "Voice Guild"}, headers=headers).json()
    channels = client.get(f"/api/v1/guilds/{guild['id']}/channels", headers=headers).json()
    text_id = channels[0]["id"]
    voice_id = channels[1]["id"]

    # Voice token fails on TEXT channel, succeeds on VOICE channel
    assert client.post(f"/api/v1/channels/{text_id}/voice/token", headers=headers).status_code == 400
    vt = client.post(f"/api/v1/channels/{voice_id}/voice/token", headers=headers)
    assert vt.status_code == 200
    assert vt.json()["room_name"].startswith("guild-")

    # Custom BYO Voice Node URL override
    patch_vn = client.patch(
        f"/api/v1/guilds/{guild['id']}/voice-node",
        json={"voice_node_url": "wss://clan-voice.example.kz"},
        headers=headers,
    )
    assert patch_vn.status_code == 200
    vt_custom = client.post(f"/api/v1/channels/{voice_id}/voice/token", headers=headers)
    assert vt_custom.status_code == 200
    assert vt_custom.json()["livekit_url"] == "wss://clan-voice.example.kz"

    # R2 presign rejects bad MIME, accepts image/png
    bad_up = client.post(
        "/api/v1/uploads/presign",
        json={"channel_id": text_id, "filename": "x.exe", "content_type": "application/x-msdownload", "size_bytes": 100},
        headers=headers,
    )
    assert bad_up.status_code == 422

    ok_up = client.post(
        "/api/v1/uploads/presign",
        json={"channel_id": text_id, "filename": "shot.png", "content_type": "image/png", "size_bytes": 2048},
        headers=headers,
    )
    assert ok_up.status_code == 201
    assert "upload_url" in ok_up.json()
    att_id = ok_up.json()["attachment_id"]

    # Attach image to message and verify it returns in message list
    from uuid import uuid4
    msg_with_img = client.post(
        f"/api/v1/channels/{text_id}/messages",
        json={"client_nonce": str(uuid4()), "content": "", "attachment_ids": [att_id]},
        headers=headers,
    )
    assert msg_with_img.status_code == 201
    assert len(msg_with_img.json()["attachments"]) == 1
    assert msg_with_img.json()["attachments"][0]["filename"] == "shot.png"

    # LiveKit webhook signature check
    assert client.post("/api/v1/webhooks/livekit", json={"event": "room_started"}).status_code == 401
    body = b'{"event":"room_started"}'
    sig = hmac.new(settings.livekit_api_secret.encode("utf-8"), body, hashlib.sha256).hexdigest()
    assert client.post("/api/v1/webhooks/livekit", content=body, headers={"Authorization": f"Bearer {sig}"}).status_code == 200

    # Telegram link + webhook secret check
    tg = client.post("/api/v1/integrations/telegram/link", headers=headers)
    assert tg.status_code == 201
    assert "t.me/" in tg.json()["bot_url"]
    assert client.post("/api/v1/webhooks/telegram", json={"update_id": 1}).status_code == 401
    assert (
        client.post(
            "/api/v1/webhooks/telegram",
            json={"update_id": 1},
            headers={"X-Telegram-Bot-Api-Secret-Token": settings.telegram_webhook_secret},
        ).status_code
        == 200
    )
