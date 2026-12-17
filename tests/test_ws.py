import asyncio
from collections.abc import AsyncGenerator
from fnmatch import fnmatchcase
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from webfront.db import Base, get_db
from webfront.main import app
import webfront.ws as ws_module


class MemoryRedisServer:
    def __init__(self) -> None:
        self.subscribers: set[MemoryRedisPubSub] = set()

    async def wait_for_subscribers(self, expected: int) -> None:
        async def wait() -> None:
            while len(self.subscribers) < expected:
                await asyncio.sleep(0.001)

        await asyncio.wait_for(wait(), timeout=1)

    async def disconnect_subscribers(self) -> None:
        for subscriber in list(self.subscribers):
            await subscriber.queue.put({"type": "close"})


class MemoryRedisPubSub:
    def __init__(self, server: MemoryRedisServer) -> None:
        self.server = server
        self.patterns: set[str] = set()
        self.queue: asyncio.Queue[dict[str, object]] = asyncio.Queue()

    async def psubscribe(self, *patterns: str) -> None:
        self.patterns.update(patterns)
        self.server.subscribers.add(self)

    async def listen(self):
        while True:
            message = await self.queue.get()
            if message.get("type") == "close":
                return
            yield message

    async def aclose(self) -> None:
        self.server.subscribers.discard(self)
        await self.queue.put({"type": "close"})


class MemoryRedis:
    def __init__(self, server: MemoryRedisServer) -> None:
        self.server = server

    def pubsub(self) -> MemoryRedisPubSub:
        return MemoryRedisPubSub(self.server)

    async def publish(self, channel: str, data: str) -> int:
        delivered = 0
        for subscriber in list(self.server.subscribers):
            if any(fnmatchcase(channel, pattern) for pattern in subscriber.patterns):
                await subscriber.queue.put({"type": "pmessage", "channel": channel, "data": data})
                delivered += 1
        return delivered

    async def aclose(self) -> None:
        return None


class FakeWebSocket:
    def __init__(self) -> None:
        self.frames: asyncio.Queue[dict[str, object]] = asyncio.Queue()

    async def send_json(self, event: dict[str, object]) -> None:
        await self.frames.put(event)


def test_voice_signaling_roster_forwarding_and_disconnect_cleanup() -> None:
    async def exercise() -> None:
        hub = ws_module.VoiceSignalingHub()
        channel_id, first_user, second_user = uuid4(), uuid4(), uuid4()
        first, second = FakeWebSocket(), FakeWebSocket()
        first_id = await hub.join(channel_id, first_user, first)
        assert await first.frames.get() == {
            "op": "voice.roster", "channel_id": str(channel_id), "participants": [], "participant_id": first_id,
        }
        second_id = await hub.join(channel_id, second_user, second)
        roster = await second.frames.get()
        assert roster["participants"] == [{"participant_id": first_id, "user_id": str(first_user)}]
        assert await first.frames.get() == {
            "op": "voice.join", "channel_id": str(channel_id), "participant_id": second_id, "user_id": str(second_user),
        }
        assert await hub.forward(channel_id, second, "voice.offer", {"target_id": first_id, "description": {"type": "offer"}})
        assert await first.frames.get() == {
            "op": "voice.offer", "channel_id": str(channel_id), "participant_id": second_id, "description": {"type": "offer"},
        }
        assert not await hub.forward(channel_id, second, "voice.offer", {"target_id": str(uuid4()), "description": {}})
        await hub.leave(second)
        assert await first.frames.get() == {"op": "voice.leave", "channel_id": str(channel_id), "participant_id": second_id}
        await hub.leave(first)
        assert not hub._rooms

    asyncio.run(exercise())


def test_removed_member_loses_local_guild_socket_subscription() -> None:
    async def exercise() -> None:
        broadcaster = ws_module.EventBroadcaster()
        user_id, guild_id = uuid4(), uuid4()
        socket = FakeWebSocket()
        broadcaster.connect_user(user_id, [guild_id], socket)

        await broadcaster.remove_user_from_guild(user_id, guild_id)

        assert socket not in broadcaster._guild_sockets[guild_id]
        assert guild_id not in broadcaster._socket_guilds[socket]
        assert await socket.frames.get() == {"op": "GUILD_ACCESS_REVOKED", "guild_id": str(guild_id)}

    asyncio.run(exercise())


def test_membership_reconciliation_revokes_access_after_a_missed_redis_event(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class EmptyMembershipSession:
        async def __aenter__(self):
            return self

        async def __aexit__(self, *_args: object) -> None:
            return None

        async def execute(self, _statement: object) -> list[tuple[object, object]]:
            return []

    monkeypatch.setattr(ws_module, "SessionLocal", EmptyMembershipSession)

    async def exercise() -> None:
        broadcaster = ws_module.EventBroadcaster()
        user_id, guild_id = uuid4(), uuid4()
        socket = FakeWebSocket()
        broadcaster.connect_user(user_id, [guild_id], socket)

        await broadcaster._reconcile_local_memberships()

        assert socket not in broadcaster._guild_sockets[guild_id]
        assert await socket.frames.get() == {"op": "GUILD_ACCESS_REVOKED", "guild_id": str(guild_id)}

    asyncio.run(exercise())


def test_redis_fanout_reaches_other_process_and_syncs_new_membership() -> None:
    async def exercise() -> None:
        server = MemoryRedisServer()
        publisher = ws_module.EventBroadcaster()
        receiver = ws_module.EventBroadcaster()
        publisher_redis = MemoryRedis(server)
        receiver_redis = MemoryRedis(server)
        await publisher.start(publisher_redis)
        await receiver.start(receiver_redis)
        await server.wait_for_subscribers(2)

        user_id = uuid4()
        guild_id = uuid4()
        socket = FakeWebSocket()
        receiver.connect_user(user_id, [], socket)  # type: ignore[arg-type]

        # Membership is created by an HTTP request handled by the other process.
        await publisher.subscribe_user_to_guild(user_id, guild_id)
        await publisher.publish_guild(guild_id, {"op": "MESSAGE_CREATE", "seq": 1})

        event = await asyncio.wait_for(socket.frames.get(), timeout=1)
        assert event == {"op": "MESSAGE_CREATE", "seq": 1}

        await publisher.publish_guild(
            guild_id,
            {"op": "GUILD_MEMBER_REMOVED", "guild_id": str(guild_id), "user_id": str(user_id)},
        )
        revoked = await asyncio.wait_for(socket.frames.get(), timeout=1)
        assert revoked == {"op": "GUILD_ACCESS_REVOKED", "guild_id": str(guild_id)}
        assert socket not in receiver._guild_sockets[guild_id]

        await publisher.stop()
        await receiver.stop()

    asyncio.run(exercise())


def test_redis_subscriber_recovery_requests_client_backfill() -> None:
    async def exercise() -> None:
        server = MemoryRedisServer()
        broadcaster = ws_module.EventBroadcaster()
        await broadcaster.start(MemoryRedis(server))
        await server.wait_for_subscribers(1)

        socket = FakeWebSocket()
        broadcaster.connect_user(uuid4(), [uuid4()], socket)  # type: ignore[arg-type]
        await server.disconnect_subscribers()

        frame = await asyncio.wait_for(socket.frames.get(), timeout=2)
        assert frame == {"op": "RESYNC_REQUIRED"}
        await broadcaster.stop()

    asyncio.run(exercise())


def test_local_websocket_delivery_survives_redis_publish_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    class UnavailableRedis:
        async def publish(self, _channel: str, _data: str) -> int:
            from redis.exceptions import RedisError

            raise RedisError("redis unavailable")

        async def aclose(self) -> None:
            return None

    async def exercise() -> None:
        broadcaster = ws_module.EventBroadcaster()
        broadcaster._redis = UnavailableRedis()  # type: ignore[assignment]
        user_id = uuid4()
        guild_id = uuid4()

        class AuthorizedMembershipSession:
            async def __aenter__(self):
                return self

            async def __aexit__(self, *_args: object) -> None:
                return None

            async def execute(self, _statement: object) -> list[tuple[object, object]]:
                return [(user_id, guild_id)]

        monkeypatch.setattr(ws_module, "SessionLocal", AuthorizedMembershipSession)
        socket = FakeWebSocket()
        broadcaster.connect_user(user_id, [guild_id], socket)  # type: ignore[arg-type]

        await broadcaster.publish_guild(guild_id, {"op": "MESSAGE_CREATE", "seq": 1})

        event = await asyncio.wait_for(socket.frames.get(), timeout=1)
        assert event["seq"] == 1
        await broadcaster.stop()

    asyncio.run(exercise())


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


def test_typing_start_requires_guild_membership_and_channel_ownership(client: TestClient) -> None:
    owner_token = client.post(
        "/api/v1/auth/register",
        json={"email": "t_owner@example.kz", "username": "t_owner", "display_name": "TOwner", "password": "supersecretpassword"},
    ).json()["access_token"]
    guild_a = client.post(
        "/api/v1/guilds",
        json={"name": "Guild A"},
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()["id"]
    chan_a = client.get(
        f"/api/v1/guilds/{guild_a}/channels",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()[0]["id"]

    outsider_token = client.post(
        "/api/v1/auth/register",
        json={"email": "t_outsider@example.kz", "username": "t_outsider", "display_name": "TOutsider", "password": "supersecretpassword"},
    ).json()["access_token"]
    guild_b = client.post(
        "/api/v1/guilds",
        json={"name": "Guild B"},
        headers={"Authorization": f"Bearer {outsider_token}"},
    ).json()["id"]

    with client.websocket_connect("/ws") as owner_ws, client.websocket_connect("/ws") as outsider_ws:
        owner_ws.send_json({"op": "AUTH", "token": owner_token})
        assert owner_ws.receive_json()["op"] == "READY"

        outsider_ws.send_json({"op": "AUTH", "token": outsider_token})
        assert outsider_ws.receive_json()["op"] == "READY"

        # 1. Outsider tries TYPING_START on Guild A (not a member)
        outsider_ws.send_json({"op": "TYPING_START", "guild_id": guild_a, "channel_id": chan_a})
        outsider_ws.send_json({"op": "PING", "ts": 10})
        err1 = outsider_ws.receive_json()
        assert err1["op"] == "ERROR"
        assert outsider_ws.receive_json() == {"op": "PONG", "ts": 10}

        # 2. Outsider tries TYPING_START on Guild B with Channel A (cross-guild channel IDOR)
        outsider_ws.send_json({"op": "TYPING_START", "guild_id": guild_b, "channel_id": chan_a})
        outsider_ws.send_json({"op": "PING", "ts": 11})
        err2 = outsider_ws.receive_json()
        assert err2["op"] == "ERROR"
        assert outsider_ws.receive_json() == {"op": "PONG", "ts": 11}

        # 3. Invalid UUID is safely ignored/rejected without disconnecting
        outsider_ws.send_json({"op": "TYPING_START", "guild_id": "not-a-uuid", "channel_id": chan_a})
        outsider_ws.send_json({"op": "PING", "ts": 99})
        assert outsider_ws.receive_json() == {"op": "PONG", "ts": 99}

        # Owner should NOT have received any spoofed TYPING_START; PING returns PONG immediately
        owner_ws.send_json({"op": "PING", "ts": 1})
        assert owner_ws.receive_json() == {"op": "PONG", "ts": 1}

        # 4. Authorized member sending TYPING_START for own guild+channel succeeds
        owner_ws.send_json({"op": "TYPING_START", "guild_id": guild_a, "channel_id": chan_a})
        typing_evt = owner_ws.receive_json()
        assert typing_evt["op"] == "TYPING_START"
        assert typing_evt["channel_id"] == chan_a


def test_voice_join_rejects_non_member_and_non_voice_channel_idor(client: TestClient) -> None:
    owner_token = client.post(
        "/api/v1/auth/register",
        json={"email": "voice_owner@example.kz", "username": "voice_owner", "display_name": "Voice Owner", "password": "supersecretpassword"},
    ).json()["access_token"]
    guild = client.post(
        "/api/v1/guilds",
        json={"name": "Voice Access Guild"},
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    channels = client.get(
        f"/api/v1/guilds/{guild['id']}/channels",
        headers={"Authorization": f"Bearer {owner_token}"},
    ).json()
    text_channel_id = channels[0]["id"]
    voice_channel_id = channels[1]["id"]

    outsider_token = client.post(
        "/api/v1/auth/register",
        json={"email": "voice_outsider@example.kz", "username": "voice_outsider", "display_name": "Voice Outsider", "password": "supersecretpassword"},
    ).json()["access_token"]

    with client.websocket_connect("/ws") as outsider_ws:
        outsider_ws.send_json({"op": "AUTH", "token": outsider_token})
        assert outsider_ws.receive_json()["op"] == "READY"

        outsider_ws.send_json({"op": "voice.join", "channel_id": voice_channel_id})
        assert outsider_ws.receive_json() == {
            "op": "ERROR",
            "code": "FORBIDDEN",
            "detail": "Not authorized for target voice channel",
        }

        # A text-channel ID must not be accepted as a voice room even by a member.
        with client.websocket_connect("/ws") as owner_ws:
            owner_ws.send_json({"op": "AUTH", "token": owner_token})
            assert owner_ws.receive_json()["op"] == "READY"
            owner_ws.send_json({"op": "voice.join", "channel_id": text_channel_id})
            assert owner_ws.receive_json() == {
                "op": "ERROR",
                "code": "FORBIDDEN",
                "detail": "Not authorized for target voice channel",
            }


def test_websocket_auth_timeout_closes_with_4001(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from starlette.websockets import WebSocketDisconnect

    monkeypatch.setattr(ws_module, "WS_AUTH_TIMEOUT_SECONDS", 0.05)
    with client.websocket_connect("/ws") as ws:
        with pytest.raises(WebSocketDisconnect) as exc_info:
            ws.receive_json()
        assert exc_info.value.code == 4001


def test_websocket_handles_non_json_and_non_dict_frames(client: TestClient) -> None:
    from starlette.websockets import WebSocketDisconnect

    # Non-dict JSON during AUTH should close cleanly with 4001, not crash.
    with client.websocket_connect("/ws") as bad_ws:
        bad_ws.send_text("[1, 2]")
        with pytest.raises(WebSocketDisconnect) as exc_info:
            bad_ws.receive_json()
        assert exc_info.value.code == 4001

    reg = client.post(
        "/api/v1/auth/register",
        json={
            "email": "ws_malformed@example.kz",
            "username": "ws_malformed",
            "display_name": "WS Malformed",
            "password": "supersecretpassword",
        },
    )
    assert reg.status_code == 201
    token = reg.json()["access_token"]

    with client.websocket_connect("/ws") as ws:
        ws.send_json({"op": "AUTH", "token": token})
        assert ws.receive_json()["op"] == "READY"

        # Non-JSON and non-dict frames must not crash the socket.
        ws.send_text("not-valid-json")
        ws.send_text("[1, 2, 3]")
        ws.send_json({"op": "PING", "ts": 7})
        assert ws.receive_json() == {"op": "PONG", "ts": 7}
