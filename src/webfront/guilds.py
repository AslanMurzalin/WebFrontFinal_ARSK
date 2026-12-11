from datetime import datetime, timedelta, timezone
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from webfront.auth import get_current_user
from webfront.db import get_db
from webfront.models import Channel, Guild, GuildMember, Invite, User
from webfront.ws import broadcaster

router = APIRouter(prefix="/api/v1", tags=["Guilds & Channels"])


class CreateGuildRequest(BaseModel):
    name: str = Field(min_length=2, max_length=64)


class GuildOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    owner_id: UUID
    icon_url: str | None
    voice_node_url: str | None = None
    created_at: datetime


class UpdateVoiceNodeRequest(BaseModel):
    voice_node_url: str | None = Field(default=None, pattern=r"^wss?://[^\s]+$")


class CreateChannelRequest(BaseModel):
    name: str = Field(min_length=1, max_length=48)
    type: str = Field(pattern=r"^(TEXT|VOICE)$")
    topic: str | None = None


class ChannelOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    guild_id: UUID
    name: str
    type: str
    topic: str | None
    position: int
    next_seq: int


class CreateInviteRequest(BaseModel):
    max_uses: int | None = Field(default=None, ge=1)
    expires_in_seconds: int | None = Field(default=None, ge=60)


class InviteOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    code: str
    guild_id: UUID
    max_uses: int | None
    uses_count: int
    expires_at: datetime | None
    created_at: datetime


async def require_guild_member(
    db: AsyncSession, guild_id: UUID, user_id: UUID, allowed_roles: tuple[str, ...] | None = None
) -> GuildMember:
    """Verify user belongs to guild and optionally holds one of allowed_roles."""
    member = await db.get(GuildMember, (guild_id, user_id))
    if not member:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not a guild member")
    if allowed_roles and member.role not in allowed_roles:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Insufficient permissions")
    return member


@router.get("/guilds", response_model=list[GuildOut])
async def list_guilds(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[GuildOut]:
    rows = await db.scalars(
        select(Guild)
        .join(GuildMember, GuildMember.guild_id == Guild.id)
        .where(GuildMember.user_id == current_user.id)
        .order_by(Guild.created_at.asc())
    )
    return [GuildOut.model_validate(g) for g in rows]


@router.post("/guilds", response_model=GuildOut, status_code=status.HTTP_201_CREATED)
async def create_guild(
    payload: CreateGuildRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GuildOut:
    guild = Guild(name=payload.name, owner_id=current_user.id)
    db.add(guild)
    await db.flush()

    db.add(GuildMember(guild_id=guild.id, user_id=current_user.id, role="OWNER"))
    db.add(Channel(guild_id=guild.id, name="general", type="TEXT", position=0))
    db.add(Channel(guild_id=guild.id, name="Lounge", type="VOICE", position=1))
    await db.commit()
    await db.refresh(guild)
    await broadcaster.subscribe_user_to_guild(current_user.id, guild.id)
    return GuildOut.model_validate(guild)


@router.patch("/guilds/{guild_id}/voice-node", response_model=GuildOut)
async def update_voice_node(
    guild_id: UUID,
    payload: UpdateVoiceNodeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GuildOut:
    """Configure an optional custom LiveKit voice node URL for a guild (OWNER only)."""
    await require_guild_member(db, guild_id, current_user.id, allowed_roles=("OWNER",))
    guild = await db.get(Guild, guild_id)
    if not guild:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guild not found")
    guild.voice_node_url = payload.voice_node_url
    await db.commit()
    await db.refresh(guild)
    return GuildOut.model_validate(guild)


@router.get("/guilds/{guild_id}/channels", response_model=list[ChannelOut])
async def list_channels(
    guild_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ChannelOut]:
    await require_guild_member(db, guild_id, current_user.id)
    rows = await db.scalars(
        select(Channel).where(Channel.guild_id == guild_id).order_by(Channel.position.asc(), Channel.created_at.asc())
    )
    return [ChannelOut.model_validate(c) for c in rows]


@router.post("/guilds/{guild_id}/channels", response_model=ChannelOut, status_code=status.HTTP_201_CREATED)
async def create_channel(
    guild_id: UUID,
    payload: CreateChannelRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ChannelOut:
    await require_guild_member(db, guild_id, current_user.id, allowed_roles=("OWNER", "MODERATOR"))
    channel = Channel(guild_id=guild_id, name=payload.name, type=payload.type, topic=payload.topic)
    db.add(channel)
    await db.commit()
    await db.refresh(channel)
    return ChannelOut.model_validate(channel)


@router.post("/guilds/{guild_id}/invites", response_model=InviteOut, status_code=status.HTTP_201_CREATED)
async def create_invite(
    guild_id: UUID,
    payload: CreateInviteRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> InviteOut:
    await require_guild_member(db, guild_id, current_user.id, allowed_roles=("OWNER", "MODERATOR"))
    expires_at = (
        datetime.now(timezone.utc) + timedelta(seconds=payload.expires_in_seconds)
        if payload and payload.expires_in_seconds
        else None
    )
    invite = Invite(
        code=secrets.token_urlsafe(6)[:8],
        guild_id=guild_id,
        creator_id=current_user.id,
        max_uses=payload.max_uses if payload else None,
        expires_at=expires_at,
    )
    db.add(invite)
    await db.commit()
    await db.refresh(invite)
    return InviteOut.model_validate(invite)


@router.post("/invites/{code}/join", response_model=GuildOut)
async def join_via_invite(
    code: str,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GuildOut:
    now = datetime.now(timezone.utc)
    existing_invite = await db.get(Invite, code)
    if not existing_invite:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invite not found")

    already_member = await db.get(GuildMember, (existing_invite.guild_id, current_user.id))
    if already_member:
        guild = await db.get(Guild, existing_invite.guild_id)
        return GuildOut.model_validate(guild)

    stmt = (
        update(Invite)
        .where(
            Invite.code == code,
            or_(Invite.max_uses.is_(None), Invite.uses_count < Invite.max_uses),
            or_(Invite.expires_at.is_(None), Invite.expires_at > now),
        )
        .values(uses_count=Invite.uses_count + 1)
        .returning(Invite.guild_id)
    )
    guild_id = await db.scalar(stmt)
    if not guild_id:
        raise HTTPException(status_code=status.HTTP_410_GONE, detail="Invite expired or exhausted")

    db.add(GuildMember(guild_id=guild_id, user_id=current_user.id, role="MEMBER"))
    await db.commit()
    await broadcaster.subscribe_user_to_guild(current_user.id, guild_id)
    guild = await db.get(Guild, guild_id)
    return GuildOut.model_validate(guild)
