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
    """In-process guild event broadcaster for WebSocket connections."""

    def __init__(self) -> None:
        self._guild_sockets: dict[UUID, set[WebSocket]] = defaultdict(set)

    def subscribe(self, guild_ids: list[UUID], ws: WebSocket) -> None:
        for gid in guild_ids:
            self._guild_sockets[gid].add(ws)

    def unsubscribe(self, guild_ids: list[UUID], ws: WebSocket) -> None:
        for gid in guild_ids:
            self._guild_sockets[gid].discard(ws)

    async def publish_guild(self, guild_id: UUID, event: dict[str, Any]) -> None:
        dead: list[WebSocket] = []
        for ws in list(self._guild_sockets.get(guild_id, ())):
            try:
                await ws.send_json(event)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self._guild_sockets[guild_id].discard(ws)


broadcaster = EventBroadcaster()


@router.websocket("/ws")
async def websocket_gateway(ws: WebSocket) -> None:
    """Real-time WebSocket gateway supporting AUTH, READY, PING/PONG, and TYPING_START."""
    await ws.accept()
    guild_ids: list[UUID] = []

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

        broadcaster.subscribe(guild_ids, ws)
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
                if gid in guild_ids:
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
        if guild_ids:
            broadcaster.unsubscribe(guild_ids, ws)
