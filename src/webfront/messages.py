from datetime import datetime
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from webfront.auth import get_current_user
from webfront.db import get_db
from webfront.guilds import require_guild_member
from webfront.models import Attachment, Channel, Message, User
from webfront.storage import create_presigned_get
from webfront.ws import broadcaster

router = APIRouter(prefix="/api/v1/channels", tags=["Messages"])


class AttachmentOut(BaseModel):
    id: UUID
    filename: str
    content_type: str
    size_bytes: int
    url: str


class CreateMessageRequest(BaseModel):
    client_nonce: UUID
    content: str = Field(default="", max_length=4000)
    reply_to_id: UUID | None = None
    attachment_ids: list[UUID] = Field(default_factory=list, max_length=5)


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    channel_id: UUID
    author_id: UUID
    author_username: str
    author_display_name: str
    seq: int
    client_nonce: UUID
    content: str
    reply_to_id: UUID | None
    attachments: list[AttachmentOut] = Field(default_factory=list)
    created_at: datetime


async def _get_member_channel(db: AsyncSession, channel_id: UUID, user_id: UUID) -> Channel:
    channel = await db.get(Channel, channel_id)
    if not channel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel not found")
    await require_guild_member(db, channel.guild_id, user_id)
    return channel


async def _attach_files_to_messages(db: AsyncSession, rows: list[Message]) -> list[MessageOut]:
    if not rows:
        return []
    msg_ids = [m.id for m in rows]
    author_ids = {m.author_id for m in rows}
    users = await db.scalars(select(User).where(User.id.in_(author_ids)))
    users_by_id = {user.id: user for user in users}
    att_rows = list(await db.scalars(select(Attachment).where(Attachment.message_id.in_(msg_ids))))
    by_msg: dict[UUID, list[AttachmentOut]] = {}
    for att in att_rows:
        if att.message_id is None:
            continue
        by_msg.setdefault(att.message_id, []).append(
            AttachmentOut(
                id=att.id,
                filename=att.filename,
                content_type=att.content_type,
                size_bytes=att.size_bytes,
                url=create_presigned_get(att.object_key),
            )
        )
    out: list[MessageOut] = []
    for m in rows:
        author = users_by_id[m.author_id]
        item = MessageOut(
            id=m.id,
            channel_id=m.channel_id,
            author_id=m.author_id,
            author_username=author.username,
            author_display_name=author.display_name,
            seq=m.seq,
            client_nonce=m.client_nonce,
            content=m.content,
            reply_to_id=m.reply_to_id,
            created_at=m.created_at,
        )
        item.attachments = by_msg.get(m.id, [])
        out.append(item)
    return out


@router.get("/{channel_id}/messages", response_model=list[MessageOut])
async def list_messages(
    channel_id: UUID,
    before_seq: int | None = Query(default=None),
    after_seq: int | None = Query(default=None),
    limit: int = Query(default=50, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[MessageOut]:
    await _get_member_channel(db, channel_id, current_user.id)

    stmt = select(Message).where(Message.channel_id == channel_id)
    if after_seq is not None:
        stmt = stmt.where(Message.seq > after_seq).order_by(Message.seq.asc()).limit(limit)
        rows = list(await db.scalars(stmt))
    else:
        if before_seq is not None:
            stmt = stmt.where(Message.seq < before_seq)
        rows = list(await db.scalars(stmt.order_by(Message.seq.desc()).limit(limit)))
        rows.reverse()

    return await _attach_files_to_messages(db, rows)


@router.post("/{channel_id}/messages", response_model=MessageOut, status_code=status.HTTP_201_CREATED)
async def create_message(
    channel_id: UUID,
    payload: CreateMessageRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageOut:
    if not payload.content.strip() and not payload.attachment_ids:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Message content or attachment required")

    channel = await _get_member_channel(db, channel_id, current_user.id)

    existing = await db.scalar(
        select(Message).where(
            Message.channel_id == channel_id,
            Message.author_id == current_user.id,
            Message.client_nonce == payload.client_nonce,
        )
    )
    if existing:
        return (await _attach_files_to_messages(db, [existing]))[0]

    if payload.reply_to_id is not None:
        reply_target = await db.scalar(
            select(Message.id).where(
                Message.id == payload.reply_to_id,
                Message.channel_id == channel_id,
            )
        )
        if not reply_target:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="reply_to_id must belong to this channel",
            )

    next_seq = await db.scalar(
        update(Channel)
        .where(Channel.id == channel_id)
        .values(next_seq=Channel.next_seq + 1)
        .returning(Channel.next_seq)
    )
    msg = Message(
        channel_id=channel_id,
        author_id=current_user.id,
        seq=next_seq,
        client_nonce=payload.client_nonce,
        content=payload.content,
        reply_to_id=payload.reply_to_id,
    )
    db.add(msg)
    await db.flush()

    if payload.attachment_ids:
        await db.execute(
            update(Attachment)
            .where(
                Attachment.id.in_(payload.attachment_ids),
                Attachment.channel_id == channel_id,
                Attachment.uploader_id == current_user.id,
                Attachment.message_id.is_(None),
            )
            .values(message_id=msg.id)
        )

    try:
        await db.commit()
    except IntegrityError:
        await db.rollback()
        existing = await db.scalar(
            select(Message).where(
                Message.channel_id == channel_id,
                Message.author_id == current_user.id,
                Message.client_nonce == payload.client_nonce,
            )
        )
        if existing:
            return (await _attach_files_to_messages(db, [existing]))[0]
        raise

    await db.refresh(msg)
    out = (await _attach_files_to_messages(db, [msg]))[0]
    await broadcaster.publish_guild(
        channel.guild_id,
        {
            "op": "MESSAGE_CREATE",
            "channel_id": str(channel_id),
            "seq": out.seq,
            "ts": out.created_at.isoformat(),
            "data": out.model_dump(mode="json"),
        },
    )
    return out
