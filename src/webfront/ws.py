from collections import defaultdict
from datetime import datetime, timezone
from typing import Any
from uuid import UUID

from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from sqlalchemy import select

from webfront.db import SessionLocal
from webfront.models import GuildMember
from webfront.security import decode_access_token

router = APIRouter(tags=["WebSocket"])


class EventBroadcaster:
    """In-process guild event broadcaster with dynamic user-to-guild subscriptions."""

    def __init__(self) -> None:
        self._guild_sockets: dict[UUID, set[WebSocket]] = defaultdict(set)
        self._user_sockets: dict[UUID, set[WebSocket]] = defaultdict(set)
        self._socket_guilds: dict[WebSocket, set[UUID]] = defaultdict(set)

    def connect_user(self, user_id: UUID, guild_ids: list[UUID], ws: WebSocket) -> None:
        self._user_sockets[user_id].add(ws)
        for gid in guild_ids:
            self._guild_sockets[gid].add(ws)
            self._socket_guilds[ws].add(gid)

    def subscribe_user_to_guild(self, user_id: UUID, guild_id: UUID) -> None:
        """Subscribe all active sockets of user_id to a newly created or joined guild."""
        for ws in list(self._user_sockets.get(user_id, ())):
            self._guild_sockets[guild_id].add(ws)
            self._socket_guilds[ws].add(guild_id)

    def disconnect_user(self, user_id: UUID, ws: WebSocket) -> None:
        self._user_sockets[user_id].discard(ws)
        for gid in self._socket_guilds.pop(ws, ()):
            self._guild_sockets[gid].discard(ws)

    async def publish_guild(self, guild_id: UUID, event: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        for ws in list(self._guild_sockets.get(guild_id, ())):
            try:
                await ws.send_json(event)
            except Exception:
                dead.append(ws)
        for ws in dead:
            for gid in self._socket_guilds.pop(ws, ()):
                self._guild_sockets[gid].discard(ws)


broadcaster = EventBroadcaster()


@router.websocket("/ws")
async def websocket_gateway(ws: WebSocket) -> None:
    """Real-time WebSocket gateway supporting AUTH, READY, PING/PONG, and TYPING_START."""
    await ws.accept()
    user_id: UUID | None = None

    try:
        auth_frame = await ws.receive_json()
        if auth_frame.get("op") != "AUTH" or not auth_frame.get("token"):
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
            frame = await ws.receive_json()
            op = frame.get("op")
            if op == "PING":
                await ws.send_json({"op": "PONG", "ts": frame.get("ts")})
            elif op == "TYPING_START" and frame.get("guild_id") and frame.get("channel_id"):
                try:
                    gid = UUID(str(frame["guild_id"]))
                except ValueError:
                    continue
                await broadcaster.publish_guild(
                    gid,
                    {
                        "op": "TYPING_START",
                        "channel_id": str(frame["channel_id"]),
                        "user_id": str(user_id),
                        "ts": datetime.now(timezone.utc).isoformat(),
                    },
                )
    except WebSocketDisconnect:
        pass
    finally:
        if user_id is not None:
            broadcaster.disconnect_user(user_id, ws)
