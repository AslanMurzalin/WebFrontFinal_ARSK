from datetime import datetime, timedelta, timezone
import secrets
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from webfront.auth import get_current_user
from webfront.db import get_db
from webfront.models import Channel, Guild, GuildMember, Invite, Message, User
from webfront.security import hash_password, verify_password
from webfront.ws import broadcaster

router = APIRouter(prefix="/api/v1", tags=["Guilds & Channels"])


class CreateGuildRequest(BaseModel):
    name: str = Field(min_length=2, max_length=64)
    is_public: bool = True
    password: str | None = Field(default=None, min_length=8, max_length=128)
    member_limit: int | None = Field(default=None, ge=2, le=100_000)


class GuildOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    name: str
    owner_id: UUID
    icon_url: str | None
    voice_node_url: str | None = None
    is_public: bool = True
    member_limit: int | None = None
    has_password: bool = False
    role: str = "MEMBER"
    created_at: datetime


class UpdateVoiceNodeRequest(BaseModel):
    voice_node_url: str | None = Field(default=None, pattern=r"^wss?://[^\s]+$")


class GuildSettingsUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=64)
    is_public: bool | None = None
    password: str | None = Field(default=None, min_length=8, max_length=128)
    clear_password: bool = False
    member_limit: int | None = Field(default=None, ge=2, le=100_000)


class JoinGuildRequest(BaseModel):
    password: str | None = Field(default=None, max_length=128)


class GuildMemberOut(BaseModel):
    user_id: UUID
    username: str
    display_name: str
    role: str
    joined_at: datetime


class ChangeMemberRoleRequest(BaseModel):
    role: str = Field(pattern=r"^(ADMIN|MODERATOR|MEMBER)$")


class DeleteMessageRequest(BaseModel):
    message_id: UUID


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


async def lock_guild(db: AsyncSession, guild_id: UUID) -> Guild:
    """Serialize permission mutations and membership-cap updates for one Guild."""
    guild = await db.scalar(select(Guild).where(Guild.id == guild_id).with_for_update())
    if not guild:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guild not found")
    return guild


@router.get("/guilds", response_model=list[GuildOut])
async def list_guilds(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[GuildOut]:
    rows = await db.execute(
        select(Guild, GuildMember.role)
        .join(GuildMember, GuildMember.guild_id == Guild.id)
        .where(GuildMember.user_id == current_user.id)
        .order_by(Guild.created_at.asc())
    )
    return [GuildOut.model_validate({**GuildOut.model_validate(guild).model_dump(), "role": role})
            for guild, role in rows]


@router.post("/guilds", response_model=GuildOut, status_code=status.HTTP_201_CREATED)
async def create_guild(
    payload: CreateGuildRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GuildOut:
    if not payload.is_public and not payload.password:
        raise HTTPException(status_code=422, detail="Private servers must have a join password")
    if payload.is_public and payload.password:
        raise HTTPException(status_code=422, detail="Public servers cannot have a join password")
    guild = Guild(
        name=payload.name,
        owner_id=current_user.id,
        is_public=payload.is_public,
        password_hash=hash_password(payload.password) if payload.password else None,
        member_limit=payload.member_limit,
    )
    db.add(guild)
    await db.flush()

    db.add(GuildMember(guild_id=guild.id, user_id=current_user.id, role="OWNER"))
    db.add(Channel(guild_id=guild.id, name="general", type="TEXT", position=0))
    db.add(Channel(guild_id=guild.id, name="Lounge", type="VOICE", position=1))
    await db.commit()
    await db.refresh(guild)
    await broadcaster.subscribe_user_to_guild(current_user.id, guild.id)
    return GuildOut.model_validate({**GuildOut.model_validate(guild).model_dump(), "role": "OWNER"})


@router.patch("/guilds/{guild_id}/voice-node", response_model=GuildOut)
async def update_voice_node(
    guild_id: UUID,
    payload: UpdateVoiceNodeRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GuildOut:
    """Configure an optional custom LiveKit voice node URL for a guild (OWNER only)."""
    guild = await lock_guild(db, guild_id)
    actor = await require_guild_member(db, guild_id, current_user.id, allowed_roles=("OWNER", "ADMIN"))
    guild.voice_node_url = payload.voice_node_url
    await db.commit()
    await db.refresh(guild)
    return GuildOut.model_validate({**GuildOut.model_validate(guild).model_dump(), "role": actor.role})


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
    await lock_guild(db, guild_id)
    await require_guild_member(db, guild_id, current_user.id, allowed_roles=("OWNER", "ADMIN", "MODERATOR"))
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
    await lock_guild(db, guild_id)
    await require_guild_member(db, guild_id, current_user.id, allowed_roles=("OWNER", "ADMIN", "MODERATOR"))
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
    payload: JoinGuildRequest | None = None,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GuildOut:
    now = datetime.now(timezone.utc)
    existing_invite = await db.get(Invite, code)
    if not existing_invite:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invite not found")

    guild = await db.get(Guild, existing_invite.guild_id)
    if not guild:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Guild not found")
    already_member = await db.get(GuildMember, (existing_invite.guild_id, current_user.id))
    if already_member:
        return GuildOut.model_validate({**GuildOut.model_validate(guild).model_dump(), "role": already_member.role})

    if not guild.is_public and (
        not guild.password_hash or not verify_password(payload.password if payload else "", guild.password_hash)
    ):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Incorrect server password")

    # Locking the guild row serializes joins on PostgreSQL, keeping the cap atomic.
    guild = await lock_guild(db, guild.id)
    # Another request for this same user may have joined while this one waited for the lock.
    already_member = await db.get(GuildMember, (guild.id, current_user.id))
    if already_member:
        return GuildOut.model_validate({**GuildOut.model_validate(guild).model_dump(), "role": already_member.role})
    if guild.member_limit is not None:
        member_count = await db.scalar(
            select(func.count()).select_from(GuildMember).where(GuildMember.guild_id == guild.id)
        )
        if member_count >= guild.member_limit:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Server is full")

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
    return GuildOut.model_validate({**GuildOut.model_validate(guild).model_dump(), "role": "MEMBER"})


@router.patch("/guilds/{guild_id}/settings", response_model=GuildOut)
async def update_guild_settings(
    guild_id: UUID,
    payload: GuildSettingsUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GuildOut:
    guild = await lock_guild(db, guild_id)
    actor_role = (await require_guild_member(db, guild_id, current_user.id, allowed_roles=("OWNER", "ADMIN"))).role
    was_public = guild.is_public
    values = payload.model_dump(exclude_unset=True)
    if "name" in values and values["name"] is not None:
        guild.name = values["name"].strip()
        if len(guild.name) < 2:
            raise HTTPException(status_code=422, detail="Server name must contain at least 2 characters")
    if "is_public" in values and values["is_public"] is not None:
        guild.is_public = values["is_public"]
    if guild.is_public and values.get("password"):
        raise HTTPException(status_code=422, detail="Public servers cannot have a join password")
    if "member_limit" in values:
        limit = values["member_limit"]
        if limit is not None:
            count = await db.scalar(
                select(func.count()).select_from(GuildMember).where(GuildMember.guild_id == guild_id)
            )
            if limit < count:
                raise HTTPException(status_code=422, detail="Member limit cannot be below current membership")
        guild.member_limit = limit
    if values.get("clear_password"):
        guild.password_hash = None
    elif values.get("password"):
        guild.password_hash = hash_password(values["password"])
    if guild.is_public:
        guild.password_hash = None
    elif was_public and not values.get("password"):
        guild.password_hash = None
    if not guild.is_public and not guild.password_hash:
        raise HTTPException(status_code=422, detail="Private servers must have a join password")
    await db.commit()
    await db.refresh(guild)
    return GuildOut.model_validate({**GuildOut.model_validate(guild).model_dump(), "role": actor_role})


@router.get("/guilds/{guild_id}/members", response_model=list[GuildMemberOut])
async def list_guild_members(
    guild_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[GuildMemberOut]:
    await lock_guild(db, guild_id)
    await require_guild_member(db, guild_id, current_user.id, allowed_roles=("OWNER", "ADMIN", "MODERATOR"))
    rows = await db.execute(
        select(GuildMember, User)
        .join(User, User.id == GuildMember.user_id)
        .where(GuildMember.guild_id == guild_id)
        .order_by(GuildMember.joined_at.asc())
    )
    return [
        GuildMemberOut(
            user_id=member.user_id,
            username=user.username,
            display_name=user.display_name,
            role=member.role,
            joined_at=member.joined_at,
        )
        for member, user in rows
    ]


@router.patch("/guilds/{guild_id}/members/{user_id}/role", response_model=GuildMemberOut)
async def change_member_role(
    guild_id: UUID,
    user_id: UUID,
    payload: ChangeMemberRoleRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> GuildMemberOut:
    await lock_guild(db, guild_id)
    actor = await require_guild_member(db, guild_id, current_user.id, allowed_roles=("OWNER", "ADMIN"))
    target = await require_guild_member(db, guild_id, user_id)
    if user_id == current_user.id or target.role == "OWNER":
        raise HTTPException(status_code=403, detail="Cannot change your own role or the owner's role")
    if actor.role == "ADMIN" and target.role == "ADMIN":
        raise HTTPException(status_code=403, detail="Admins cannot change other admins")
    if payload.role == "ADMIN" and actor.role != "OWNER":
        raise HTTPException(status_code=403, detail="Only the owner can appoint admins")
    target.role = payload.role
    await db.commit()
    await db.refresh(target)
    user = await db.get(User, user_id)
    return GuildMemberOut(user_id=user_id, username=user.username, display_name=user.display_name,
                          role=target.role, joined_at=target.joined_at)


@router.delete("/guilds/{guild_id}/members/{user_id}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_guild_member(
    guild_id: UUID,
    user_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await lock_guild(db, guild_id)
    actor = await require_guild_member(db, guild_id, current_user.id, allowed_roles=("OWNER", "ADMIN", "MODERATOR"))
    target = await require_guild_member(db, guild_id, user_id)
    if user_id == current_user.id or target.role == "OWNER":
        raise HTTPException(status_code=403, detail="Cannot remove yourself or the owner")
    if actor.role == "MODERATOR" and target.role != "MEMBER":
        raise HTTPException(status_code=403, detail="Moderators can remove members only")
    if actor.role == "ADMIN" and target.role == "ADMIN":
        raise HTTPException(status_code=403, detail="Admins cannot remove other admins")
    await db.delete(target)
    await db.commit()
    await broadcaster.remove_user_from_guild(user_id, guild_id)
    await broadcaster.publish_guild(guild_id, {"op": "GUILD_MEMBER_REMOVED", "guild_id": str(guild_id),
                                                 "user_id": str(user_id)})


@router.delete("/guilds/{guild_id}/messages/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_guild_message(
    guild_id: UUID,
    message_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> None:
    await lock_guild(db, guild_id)
    actor = await require_guild_member(db, guild_id, current_user.id, allowed_roles=("OWNER", "ADMIN", "MODERATOR"))
    row = await db.execute(
        select(Message, Channel, GuildMember)
        .join(Channel, Channel.id == Message.channel_id)
        .outerjoin(GuildMember, (GuildMember.guild_id == Channel.guild_id) & (GuildMember.user_id == Message.author_id))
        .where(Message.id == message_id, Channel.guild_id == guild_id)
    )
    result = row.first()
    if not result:
        raise HTTPException(status_code=404, detail="Message not found")
    message, channel, author = result
    author_role = author.role if author else "MEMBER"
    if author_role == "OWNER" or (actor.role == "ADMIN" and author_role == "ADMIN"):
        raise HTTPException(status_code=403, detail="Cannot delete messages from an equal or higher role")
    if actor.role == "MODERATOR" and author_role != "MEMBER":
        raise HTTPException(status_code=403, detail="Moderators can delete member messages only")
    await db.delete(message)
    await db.commit()
    await broadcaster.publish_guild(guild_id, {"op": "MESSAGE_DELETE", "channel_id": str(channel.id),
                                                "message_id": str(message_id)})
