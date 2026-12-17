import asyncio
from collections import defaultdict
from contextlib import suppress
from datetime import datetime, timezone
import json
import logging
import random
from typing import Any
from uuid import UUID, uuid4

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from redis.asyncio import from_url as redis_from_url
from redis.exceptions import RedisError
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from webfront.config import settings
from webfront.db import SessionLocal
from webfront.models import Channel, GuildMember
from webfront.security import decode_access_token

router = APIRouter(tags=["WebSocket"])
logger = logging.getLogger(__name__)
WS_AUTH_TIMEOUT_SECONDS = 10.0


async def _receive_json_dict(ws: WebSocket) -> dict[str, Any] | None:
    """Receive a WebSocket text frame and parse it as a JSON object; return None otherwise."""
    raw = await ws.receive_text()
    try:
        parsed = json.loads(raw)
    except json.JSONDecodeError:
        return None
    if not isinstance(parsed, dict):
        return None
    return parsed
_MEMBERSHIP_RECONCILE_INTERVAL_SECONDS = 5


class VoiceSignalingHub:
    """In-process WebRTC signaling rooms keyed by voice channel.

    A participant is represented by one authenticated WebSocket.  The gateway
    performs the guild/channel membership check before calling these methods;
    this class then guarantees that signaling is only delivered to peers in the
    same authorized room.
    """

    def __init__(self) -> None:
        self._rooms: dict[UUID, dict[str, tuple[UUID, WebSocket]]] = defaultdict(dict)
        self._socket_participants: dict[WebSocket, tuple[UUID, str]] = {}

    async def join(self, channel_id: UUID, user_id: UUID, ws: WebSocket) -> str:
        participant_id = str(uuid4())
        room = self._rooms[channel_id]
        roster = [
            {"participant_id": peer_id, "user_id": str(peer_user_id)}
            for peer_id, (peer_user_id, _peer_ws) in room.items()
        ]
        room[participant_id] = (user_id, ws)
        self._socket_participants[ws] = (channel_id, participant_id)
        await ws.send_json({"op": "voice.roster", "channel_id": str(channel_id), "participants": roster, "participant_id": participant_id})
        await self._broadcast(
            channel_id,
            {"op": "voice.join", "channel_id": str(channel_id), "participant_id": participant_id, "user_id": str(user_id)},
            exclude=ws,
        )
        return participant_id

    async def forward(self, channel_id: UUID, sender: WebSocket, op: str, payload: dict[str, Any]) -> bool:
        sender_state = self._socket_participants.get(sender)
        if not sender_state or sender_state[0] != channel_id:
            return False
        _channel, sender_id = sender_state
        target_id = payload.get("target_id")
        if not isinstance(target_id, str) or target_id == sender_id:
            return False
        target = self._rooms.get(channel_id, {}).get(target_id)
        if not target:
            return False
        event = {"op": op, "channel_id": str(channel_id), "participant_id": sender_id, **payload}
        event.pop("target_id", None)
        await target[1].send_json(event)
        return True

    async def leave(self, ws: WebSocket) -> None:
        state = self._socket_participants.pop(ws, None)
        if not state:
            return
        channel_id, participant_id = state
        room = self._rooms.get(channel_id)
        if not room:
            return
        room.pop(participant_id, None)
        if not room:
            self._rooms.pop(channel_id, None)
        else:
            await self._broadcast(
                channel_id,
                {"op": "voice.leave", "channel_id": str(channel_id), "participant_id": participant_id},
            )

    async def _broadcast(self, channel_id: UUID, event: dict[str, Any], exclude: WebSocket | None = None) -> None:
        for _participant_id, (_user_id, peer_ws) in list(self._rooms.get(channel_id, {}).items()):
            if peer_ws is exclude:
                continue
            try:
                await peer_ws.send_json(event)
            except Exception:
                await self.leave(peer_ws)

    def clear(self) -> None:
        self._rooms.clear()
        self._socket_participants.clear()


class EventBroadcaster:
    """Fan out guild events through Redis to local authenticated WebSocket connections."""

    def __init__(self) -> None:
        self._guild_sockets: dict[UUID, set[WebSocket]] = defaultdict(set)
        self._user_sockets: dict[UUID, set[WebSocket]] = defaultdict(set)
        self._socket_guilds: dict[WebSocket, set[UUID]] = defaultdict(set)
        self._redis: Any | None = None
        self._listener_task: asyncio.Task[None] | None = None
        self._membership_task: asyncio.Task[None] | None = None
        self._membership_sync_required = False
        self._instance_id = str(uuid4())

    @property
    def redis_client(self) -> Any | None:
        return self._redis

    async def start(self, redis_client: Any | None = None) -> None:
        """Start one Redis pattern subscriber for this application process."""
        if self._listener_task and not self._listener_task.done():
            return
        self._redis = redis_client if redis_client is not None else redis_from_url(
            settings.redis_url,
            decode_responses=True,
            socket_connect_timeout=1,
            socket_timeout=5,
        )
        self._listener_task = asyncio.create_task(self._listen_for_events())
        self._membership_task = asyncio.create_task(self._reconcile_memberships_periodically())

    async def stop(self) -> None:
        task, self._listener_task = self._listener_task, None
        if task:
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task
        membership_task, self._membership_task = self._membership_task, None
        if membership_task:
            membership_task.cancel()
            with suppress(asyncio.CancelledError):
                await membership_task
        redis_client, self._redis = self._redis, None
        if redis_client:
            with suppress(RedisError, TimeoutError, OSError):
                await redis_client.aclose()

    async def _listen_for_events(self) -> None:
        delay = 0.5
        needs_resync = False
        while self._redis:
            pubsub = self._redis.pubsub()
            try:
                await pubsub.psubscribe("guild:*:events", "user:*:membership_events")
                if needs_resync:
                    self._membership_sync_required = True
                    await self._broadcast_all({"op": "RESYNC_REQUIRED"})
                    self._membership_sync_required = not await self._reconcile_local_memberships()
                    needs_resync = False
                delay = 0.5
                async for message in pubsub.listen():
                    if message.get("type") != "pmessage":
                        continue
                    raw_data = message.get("data")
                    if isinstance(raw_data, bytes):
                        raw_data = raw_data.decode("utf-8")
                    try:
                        envelope = json.loads(raw_data)
                        if not isinstance(envelope, dict):
                            continue
                        await self._handle_envelope(envelope)
                    except (TypeError, ValueError, KeyError):
                        logger.warning("Ignoring malformed Redis realtime event")
                needs_resync = True
            except asyncio.CancelledError:
                raise
            except (RedisError, TimeoutError, OSError):
                needs_resync = True
                self._membership_sync_required = True
                logger.warning("Redis realtime subscription disconnected; retrying")
            finally:
                with suppress(RedisError, TimeoutError, OSError):
                    await pubsub.aclose()

            await asyncio.sleep(delay + random.uniform(0, delay * 0.2))
            delay = min(delay * 2, 10)

    async def _handle_envelope(self, envelope: dict[str, Any]) -> None:
        if envelope.get("origin") == self._instance_id:
            return
        kind = envelope.get("kind")
        if kind == "guild":
            await self._deliver_guild(UUID(envelope["guild_id"]), envelope["event"])
        elif kind == "membership":
            user_id = UUID(envelope["user_id"])
            guild_id = UUID(envelope["guild_id"])
            if envelope.get("action") == "remove":
                await self._remove_local_user_from_guild(user_id, guild_id)
            else:
                self._subscribe_local_user_to_guild(user_id, guild_id)

    def connect_user(self, user_id: UUID, guild_ids: list[UUID], ws: WebSocket) -> None:
        self._user_sockets[user_id].add(ws)
        for gid in guild_ids:
            self._guild_sockets[gid].add(ws)
            self._socket_guilds[ws].add(gid)

    def _subscribe_local_user_to_guild(self, user_id: UUID, guild_id: UUID) -> None:
        for ws in list(self._user_sockets.get(user_id, ())):
            self._guild_sockets[guild_id].add(ws)
            self._socket_guilds[ws].add(guild_id)

    async def subscribe_user_to_guild(self, user_id: UUID, guild_id: UUID) -> None:
        """Update local sockets and synchronize membership across application processes."""
        self._subscribe_local_user_to_guild(user_id, guild_id)
        await self._publish(
            f"user:{user_id}:membership_events",
            {"kind": "membership", "user_id": str(user_id), "guild_id": str(guild_id)},
        )

    async def _remove_local_user_from_guild(self, user_id: UUID, guild_id: UUID) -> None:
        for ws in list(self._user_sockets.get(user_id, ())):
            if guild_id not in self._socket_guilds.get(ws, set()):
                continue
            with suppress(Exception):
                await ws.send_json({"op": "GUILD_ACCESS_REVOKED", "guild_id": str(guild_id)})
            self._socket_guilds[ws].discard(guild_id)
            self._guild_sockets[guild_id].discard(ws)

    async def remove_user_from_guild(self, user_id: UUID, guild_id: UUID) -> None:
        """Revoke guild events from the removed member on every API process."""
        await self._remove_local_user_from_guild(user_id, guild_id)
        await self._publish(
            f"user:{user_id}:membership_events",
            {"kind": "membership", "action": "remove", "user_id": str(user_id), "guild_id": str(guild_id)},
        )

    async def _reconcile_local_memberships(self) -> bool:
        """Rebuild local socket subscriptions from PostgreSQL after missed Redis events."""
        user_ids = list(self._user_sockets)
        if not user_ids:
            return True
        try:
            memberships: dict[UUID, set[UUID]] = defaultdict(set)
            async with asyncio.timeout(1.5):
                async with SessionLocal() as db:
                    rows = await db.execute(
                        select(GuildMember.user_id, GuildMember.guild_id).where(GuildMember.user_id.in_(user_ids))
                    )
                    for user_id, guild_id in rows:
                        memberships[user_id].add(guild_id)
        except (SQLAlchemyError, OSError, TimeoutError):
            logger.warning("Could not reconcile WebSocket memberships from PostgreSQL", exc_info=True)
            return False

        for user_id, sockets in list(self._user_sockets.items()):
            current_guilds = set().union(*(self._socket_guilds.get(ws, set()) for ws in sockets))
            desired_guilds = memberships.get(user_id, set())
            for guild_id in current_guilds - desired_guilds:
                await self._remove_local_user_from_guild(user_id, guild_id)
            for guild_id in desired_guilds - current_guilds:
                self._subscribe_local_user_to_guild(user_id, guild_id)
        return True

    async def _reconcile_memberships_periodically(self) -> None:
        while True:
            await asyncio.sleep(_MEMBERSHIP_RECONCILE_INTERVAL_SECONDS)
            await self._reconcile_local_memberships()

    def disconnect_user(self, user_id: UUID, ws: WebSocket) -> None:
        self._user_sockets[user_id].discard(ws)
        for gid in self._socket_guilds.pop(ws, ()):
            self._guild_sockets[gid].discard(ws)

    async def _deliver_guild(self, guild_id: UUID, event: dict[str, Any]) -> None:
        if event.get("op") == "GUILD_MEMBER_REMOVED" and event.get("user_id"):
            try:
                await self._remove_local_user_from_guild(UUID(event["user_id"]), guild_id)
            except (TypeError, ValueError):
                logger.warning("Ignoring malformed guild membership removal event")
        if self._membership_sync_required:
            self._membership_sync_required = not await self._reconcile_local_memberships()
            if self._membership_sync_required:
                logger.warning("Suppressing guild WebSocket fan-out until membership state can be verified")
                return
        dead: list[WebSocket] = []
        for ws in list(self._guild_sockets.get(guild_id, ())):
            try:
                await ws.send_json(event)
            except Exception:
                dead.append(ws)
        for ws in dead:
            for gid in self._socket_guilds.pop(ws, ()):
                self._guild_sockets[gid].discard(ws)

    async def _broadcast_all(self, event: dict[str, Any]) -> None:
        sockets = {ws for user_sockets in self._user_sockets.values() for ws in user_sockets}
        for ws in sockets:
            try:
                await ws.send_json(event)
            except Exception:
                logger.warning("Could not send realtime control event to a WebSocket")

    async def _publish(self, channel: str, envelope: dict[str, Any]) -> None:
        if not self._redis:
            self._membership_sync_required = True
            return
        try:
            await asyncio.wait_for(
                self._redis.publish(
                    channel,
                    json.dumps({**envelope, "origin": self._instance_id}, separators=(",", ":")),
                ),
                timeout=1.5,
            )
        except (RedisError, TimeoutError, OSError):
            self._membership_sync_required = True
            logger.warning("Could not publish realtime event to Redis; local delivery will verify membership first")

    async def publish_guild(self, guild_id: UUID, event: dict[str, Any]) -> None:
        """Deliver locally, then fan out the event to WebSocket processes through Redis."""
        await self._publish(
            f"guild:{guild_id}:events",
            {"kind": "guild", "guild_id": str(guild_id), "event": event},
        )
        await self._deliver_guild(guild_id, event)


broadcaster = EventBroadcaster()
voice_hub = VoiceSignalingHub()


@router.websocket("/ws")
async def websocket_gateway(ws: WebSocket) -> None:
    """Real-time gateway supporting messages, typing, and WebRTC signaling."""
    await ws.accept()
    user_id: UUID | None = None

    try:
        try:
            auth_frame = await asyncio.wait_for(
                _receive_json_dict(ws),
                timeout=WS_AUTH_TIMEOUT_SECONDS,
            )
        except asyncio.TimeoutError:
            await ws.close(code=4001)
            return
        if not auth_frame or auth_frame.get("op") != "AUTH" or not auth_frame.get("token"):
            await ws.close(code=4001)
            return

        user_id = decode_access_token(auth_frame["token"])
        if not user_id:
            await ws.close(code=4001)
            return

        async with SessionLocal() as db:
            guild_ids = list(
                await db.scalars(select(GuildMember.guild_id).where(GuildMember.user_id == user_id))
            )

        broadcaster.connect_user(user_id, guild_ids, ws)
        await ws.send_json(
            {
                "op": "READY",
                "user_id": str(user_id),
                "guild_ids": [str(gid) for gid in guild_ids],
                "ts": datetime.now(timezone.utc).isoformat(),
            }
        )

        while True:
            frame = await _receive_json_dict(ws)
            if frame is None:
                continue
            op = frame.get("op")
            if op == "PING":
                await ws.send_json({"op": "PONG", "ts": frame.get("ts")})
            elif isinstance(op, str) and op.startswith("voice."):
                try:
                    channel_id = UUID(str(frame.get("channel_id")))
                except (TypeError, ValueError):
                    await ws.send_json({"op": "ERROR", "code": "INVALID_CHANNEL", "detail": "A valid channel_id is required"})
                    continue
                async with SessionLocal() as db:
                    channel = await db.scalar(select(Channel).where(Channel.id == channel_id))
                    is_member = channel is not None and await db.scalar(
                        select(GuildMember.guild_id).where(
                            GuildMember.guild_id == channel.guild_id,
                            GuildMember.user_id == user_id,
                        )
                    )
                if channel is None or is_member is None or channel.type != "VOICE":
                    await ws.send_json({"op": "ERROR", "code": "FORBIDDEN", "detail": "Not authorized for target voice channel"})
                    continue
                if op == "voice.join":
                    await voice_hub.leave(ws)
                    await voice_hub.join(channel_id, user_id, ws)
                elif op == "voice.leave":
                    await voice_hub.leave(ws)
                elif op in {"voice.offer", "voice.answer", "voice.ice"}:
                    payload = frame.get("description") if op != "voice.ice" else frame.get("candidate")
                    if payload is None:
                        await ws.send_json({"op": "ERROR", "code": "INVALID_SIGNAL", "detail": "A description/candidate is required"})
                        continue
                    await voice_hub.forward(channel_id, ws, op, {"target_id": frame.get("target_id"), "description": payload} if op != "voice.ice" else {"target_id": frame.get("target_id"), "candidate": payload})
            elif op == "TYPING_START" and frame.get("guild_id") and frame.get("channel_id"):
                try:
                    gid = UUID(str(frame["guild_id"]))
                    cid = UUID(str(frame["channel_id"]))
                except ValueError:
                    continue
                async with SessionLocal() as db:
                    is_member = await db.scalar(
                        select(GuildMember.guild_id).where(
                            GuildMember.guild_id == gid,
                            GuildMember.user_id == user_id,
                        )
                    )
                    channel_in_guild = await db.scalar(
                        select(Channel.id).where(
                            Channel.id == cid,
                            Channel.guild_id == gid,
                        )
                    )
                if is_member is None or channel_in_guild is None:
                    await ws.send_json(
                        {
                            "op": "ERROR",
                            "code": "FORBIDDEN",
                            "detail": "Not authorized for target guild or channel",
                        }
                    )
                    continue
                await broadcaster.publish_guild(
                    gid,
                    {
                        "op": "TYPING_START",
                        "channel_id": str(cid),
                        "user_id": str(user_id),
                        "ts": datetime.now(timezone.utc).isoformat(),
                    },
                )
    except WebSocketDisconnect:
        pass
    finally:
        await voice_hub.leave(ws)
        if user_id is not None:
            broadcaster.disconnect_user(user_id, ws)
