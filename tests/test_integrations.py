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
        app.state.rate_limit_redis = None
        app.state.telegram_dev_dispatcher = None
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
    assert client.post("/api/v1/webhooks/telegram", json={"update_id": 1, "message": {"text": "/start"}}).status_code == 401
    assert client.post(
        "/api/v1/webhooks/telegram",
        json={"update_id": 1, "message": {"text": "/start"}},
        headers={"X-Telegram-Bot-Api-Secret-Token": settings.telegram_webhook_secret},
    ).status_code == 422


def test_telegram_dev_webhook_authorizes_dispatches_and_deduplicates(client: TestClient, monkeypatch) -> None:
    class FakeRedis:
        values: dict[str, str] = {}

        async def set(self, key: str, value: str, nx: bool = False, ex: int | None = None) -> bool:
            if nx and key in self.values:
                return False
            self.values[key] = value
            return True

        async def get(self, key: str) -> str | None:
            return self.values.get(key)

        async def delete(self, key: str) -> None:
            self.values.pop(key, None)

    monkeypatch.setattr(settings, "telegram_allowed_user_ids", "42")
    fake_redis = FakeRedis()
    app.state.rate_limit_redis = fake_redis
    dispatches: list[dict[str, object]] = []

    async def dispatch(**kwargs: object) -> dict[str, object]:
        dispatches.append(kwargs)
        return {
            "status": "accepted",
            "input_kind": "text",
            "intake_text": str(kwargs["task"]),
            "run_id": "run-123",
            "issue_url": "https://github.com/example/repo/issues/12",
        }

    app.state.telegram_dev_dispatcher = dispatch
    payload = {
        "update_id": 321,
        "message": {"from": {"id": 42}, "chat": {"id": 99}, "text": "/dev fix reconnect"},
    }
    headers = {"X-Telegram-Bot-Api-Secret-Token": settings.telegram_webhook_secret}

    unauthorized = {**payload, "update_id": 320, "message": {**payload["message"], "from": {"id": 7}}}
    assert client.post("/api/v1/webhooks/telegram", json=unauthorized, headers=headers).status_code == 403
    first = client.post("/api/v1/webhooks/telegram", json=payload, headers=headers)
    retry = client.post("/api/v1/webhooks/telegram", json=payload, headers=headers)
    assert first.status_code == 200
    assert first.json()["issue_url"].endswith("/issues/12")
    assert retry.json() == first.json()
    assert len(dispatches) == 1
    assert dispatches[0] == {"task": "fix reconnect", "update_id": 321, "sender_id": 42, "chat_id": 99}


def test_telegram_dev_webhook_fails_closed_without_runner(client: TestClient, monkeypatch) -> None:
    monkeypatch.setattr(settings, "telegram_allowed_user_ids", "42")
    app.state.rate_limit_redis = None
    app.state.telegram_dev_dispatcher = None
    response = client.post(
        "/api/v1/webhooks/telegram",
        json={
            "update_id": 7,
            "message": {"from": {"id": 42}, "chat": {"id": 99}, "text": "/dev add tests"},
        },
        headers={"X-Telegram-Bot-Api-Secret-Token": settings.telegram_webhook_secret},
    )
    assert response.status_code == 503


def test_phone_dev_webhook_normalizes_text_and_voice_with_mock_stt() -> None:
    from webfront.integrations import build_phone_dev_result

    text = build_phone_dev_result({"message": {"text": "/fix reconnect timeout"}})
    assert text.status == "accepted"
    assert text.input_kind == "text"
    assert text.intake_text == "/fix reconnect timeout"

    voice = build_phone_dev_result({"message": {"voice": {"file_id": "fixture-voice"}}})
    assert voice.input_kind == "voice"
    assert voice.intake_text == "[voice:fixture-voice]"


def test_phone_dev_webhook_rejects_missing_text_or_voice() -> None:
    from webfront.integrations import build_phone_dev_result

    with pytest.raises(ValueError, match="text or voice"):
        build_phone_dev_result({"message": {}})


def test_phone_webhook_delegates_to_configured_orchestrator_handler(client: TestClient) -> None:
    async def handler(intake_text: str):
        from webfront.integrations import PhoneDevResult

        return PhoneDevResult(
            status="awaiting_approval",
            input_kind="text",
            intake_text=intake_text,
            issue_url="https://github.com/example/qazcord/issues/1",
            pr_url="https://github.com/example/qazcord/pull/2",
        )

    app.state.phone_dev_handler = handler
    try:
        response = client.post(
            "/api/v1/webhooks/telegram",
            json={"message": {"text": "add voice reconnect"}},
            headers={"X-Telegram-Bot-Api-Secret-Token": settings.telegram_webhook_secret},
        )
        assert response.status_code == 200
        assert response.json()["issue_url"].endswith("/issues/1")
        assert response.json()["pr_url"].endswith("/pull/2")
    finally:
        app.state.phone_dev_handler = None


def test_ensure_bucket_ready_uses_configured_cors_origins(monkeypatch) -> None:
    from webfront import storage
    from webfront.config import Settings

    cors_calls: list[dict] = []

    class FakeS3Client:
        def head_bucket(self, Bucket: str) -> None:
            return None

        def put_bucket_cors(self, Bucket: str, CORSConfiguration: dict) -> None:
            cors_calls.append({"Bucket": Bucket, "CORSConfiguration": CORSConfiguration})

    monkeypatch.setattr(storage, "get_s3_client", lambda: FakeS3Client())

    prod_settings = Settings(
        app_env="prod",
        storage_provider="s3",
        cors_origins="https://app.qazcord.kz, https://dev.qazcord.kz",
        jwt_secret="prod-jwt-secret-value-at-least-32-chars-long",
        livekit_api_secret="prod-livekit-secret-value-at-least-32-chars",
        telegram_webhook_secret="prod-telegram-secret-at-least-32-chars-long",
        s3_secret_key="prod-s3-secret-key-value-at-least-32-chars",
    )
    monkeypatch.setattr(storage, "settings", prod_settings)
    storage.ensure_bucket_ready()
    assert len(cors_calls) == 1
    allowed = cors_calls[0]["CORSConfiguration"]["CORSRules"][0]["AllowedOrigins"]
    assert allowed == ["https://app.qazcord.kz", "https://dev.qazcord.kz"]
    assert "*" not in allowed

    cors_calls.clear()
    dev_settings = Settings(app_env="dev", storage_provider="s3", cors_origins="")
    monkeypatch.setattr(storage, "settings", dev_settings)
    storage.ensure_bucket_ready()
    assert len(cors_calls) == 1
    assert cors_calls[0]["CORSConfiguration"]["CORSRules"][0]["AllowedOrigins"] == [
        "http://localhost:3000"
    ]

    cors_calls.clear()
    prod_empty_cors = Settings(
        app_env="prod",
        storage_provider="s3",
        cors_origins="",
        jwt_secret="prod-jwt-secret-value-at-least-32-chars-long",
        livekit_api_secret="prod-livekit-secret-value-at-least-32-chars",
        telegram_webhook_secret="prod-telegram-secret-at-least-32-chars-long",
        s3_secret_key="prod-s3-secret-key-value-at-least-32-chars",
    )
    monkeypatch.setattr(storage, "settings", prod_empty_cors)
    storage.ensure_bucket_ready()
    assert cors_calls == []


def test_presign_upload_enforces_size_limit_and_s3_content_length(client, monkeypatch) -> None:
    from webfront import storage
    from webfront.config import Settings
    from webfront.integrations import MAX_UPLOAD_BYTES

    presign_calls: list[dict] = []

    class FakeS3Client:
        def generate_presigned_url(self, operation: str, Params: dict, ExpiresIn: int) -> str:
            presign_calls.append({"operation": operation, "Params": Params, "ExpiresIn": ExpiresIn})
            return f"https://s3.example.kz/{Params['Bucket']}/{Params['Key']}?signed=1"

    monkeypatch.setattr(storage, "get_s3_client", lambda: FakeS3Client())
    monkeypatch.setattr(storage, "settings", Settings(storage_provider="s3"))

    url = storage.create_presigned_put(
        "channels/1/shot.png",
        "image/png",
        content_length=2048,
        expires_in=300,
    )
    assert url.startswith("https://s3.example.kz/")
    assert presign_calls[0]["Params"]["ContentLength"] == 2048

    # Over MAX_UPLOAD_BYTES and zero/negative sizes are rejected at API boundary with 422.
    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "uploadlimit@example.kz",
            "username": "uploadlimit",
            "display_name": "Upload Limit",
            "password": "supersecretpassword",
        },
    )
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}
    guild = client.post("/api/v1/guilds", json={"name": "Limit Guild"}, headers=headers)
    assert guild.status_code == 201
    ch_id = client.get(f"/api/v1/guilds/{guild.json()['id']}/channels", headers=headers).json()[0]["id"]

    too_big = client.post(
        "/api/v1/uploads/presign",
        json={
            "channel_id": ch_id,
            "filename": "huge.png",
            "content_type": "image/png",
            "size_bytes": MAX_UPLOAD_BYTES + 1,
        },
        headers=headers,
    )
    assert too_big.status_code == 422

    zero_size = client.post(
        "/api/v1/uploads/presign",
        json={
            "channel_id": ch_id,
            "filename": "empty.png",
            "content_type": "image/png",
            "size_bytes": 0,
        },
        headers=headers,
    )
    assert zero_size.status_code == 422

    presign_calls.clear()
    ok = client.post(
        "/api/v1/uploads/presign",
        json={
            "channel_id": ch_id,
            "filename": "ok.png",
            "content_type": "image/png",
            "size_bytes": 4096,
        },
        headers=headers,
    )
    assert ok.status_code == 201
    assert presign_calls[0]["Params"]["ContentLength"] == 4096
