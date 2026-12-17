from datetime import datetime, timedelta, timezone
import hashlib
import hmac
import inspect
import secrets
from uuid import UUID, uuid4

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
import jwt
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from webfront.auth import get_current_user
from webfront.config import settings
from webfront.db import get_db
from webfront.guilds import require_guild_member
from webfront.models import Attachment, Channel, Guild, User
from webfront.storage import create_presigned_put
from webfront.ws import broadcaster

router = APIRouter(prefix="/api/v1", tags=["Integrations"])

ALLOWED_MIME_TYPES = {
    "image/png",
    "image/jpeg",
    "image/webp",
    "image/gif",
    "application/pdf",
    "text/plain",
}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024  # 10 MB

# In-memory short-lived code store for dev/mock mode; Redis used in prod.
_tg_link_codes: dict[str, UUID] = {}


class PresignUploadRequest(BaseModel):
    channel_id: UUID
    filename: str = Field(max_length=255)
    content_type: str
    size_bytes: int = Field(ge=1, le=MAX_UPLOAD_BYTES)


class PresignUploadResponse(BaseModel):
    attachment_id: UUID
    upload_url: str
    expires_in: int = 300


class PhoneDevResult(BaseModel):
    """Deterministic webhook contract; external Telegram/STT calls stay behind adapters."""

    status: str
    input_kind: str
    intake_text: str
    run_id: str | None = None
    issue_url: str | None = None
    preview_url: str | None = None
    pr_url: str | None = None
    test_summary: str = "queued; results pending"
    token_cost: str = "not metered"


def transcribe_telegram_voice(voice: dict[str, object]) -> str:
    """Mock STT adapter used in CI; production workers can replace it without Telegram coupling."""
    file_id = voice.get("file_id")
    if not isinstance(file_id, str) or not file_id:
        raise ValueError("Telegram voice payload requires file_id")
    return f"[voice:{file_id}]"


def build_phone_dev_result(update: dict[str, object]) -> PhoneDevResult:
    """Normalize text/voice updates into an orchestrator intake response."""
    message = update.get("message")
    if not isinstance(message, dict):
        raise ValueError("Telegram update must contain message")
    voice = message.get("voice")
    if isinstance(voice, dict):
        return PhoneDevResult(status="accepted", input_kind="voice", intake_text=transcribe_telegram_voice(voice))
    text = message.get("text")
    if not isinstance(text, str) or not text.strip():
        raise ValueError("Telegram message requires text or voice")
    return PhoneDevResult(status="accepted", input_kind="text", intake_text=text.strip())


def parse_telegram_dev_command(update: dict[str, object]) -> tuple[int, int, str]:
    """Extract a /dev task and Telegram identity from a text update."""
    message = update.get("message")
    if not isinstance(message, dict):
        raise ValueError("Telegram update must contain message")
    sender = message.get("from")
    chat = message.get("chat")
    sender_id = sender.get("id") if isinstance(sender, dict) else None
    chat_id = chat.get("id") if isinstance(chat, dict) else None
    if not isinstance(sender_id, int) or not isinstance(chat_id, int):
        raise ValueError("Telegram update must contain sender and chat IDs")
    text = message.get("text")
    if not isinstance(text, str):
        raise ValueError("Only text /dev commands are supported")
    command, _, task = text.strip().partition(" ")
    if command != "/dev" or not task.strip():
        raise ValueError("Use /dev <task>")
    task = task.strip()
    if len(task) > 2000:
        raise ValueError("Task must be at most 2000 characters")
    return sender_id, chat_id, task


class VoiceTokenResponse(BaseModel):
    token: str
    livekit_url: str
    room_name: str


class TelegramLinkResponse(BaseModel):
    code: str
    bot_url: str
    expires_in: int = 600


@router.post("/uploads/presign", response_model=PresignUploadResponse, status_code=status.HTTP_201_CREATED)
async def presign_upload(
    payload: PresignUploadRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> PresignUploadResponse:
    """Issue a presigned S3/R2 PUT URL for an allowlisted attachment (<= 10MB)."""
    if payload.content_type not in ALLOWED_MIME_TYPES:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_CONTENT, detail="Unsupported MIME type")

    channel = await db.get(Channel, payload.channel_id)
    if not channel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel not found")
    await require_guild_member(db, channel.guild_id, current_user.id)

    attachment_id = uuid4()
    safe_name = payload.filename.replace("/", "_").replace("\\", "_")
    object_key = f"channels/{channel.id}/{attachment_id}/{safe_name}"
    db.add(
        Attachment(
            id=attachment_id,
            channel_id=channel.id,
            uploader_id=current_user.id,
            object_key=object_key,
            filename=safe_name,
            content_type=payload.content_type,
            size_bytes=payload.size_bytes,
        )
    )
    await db.commit()
    upload_url = create_presigned_put(
        object_key,
        payload.content_type,
        content_length=payload.size_bytes,
        expires_in=300,
    )
    return PresignUploadResponse(attachment_id=attachment_id, upload_url=upload_url, expires_in=300)


@router.post("/channels/{channel_id}/voice/token", response_model=VoiceTokenResponse)
async def create_voice_token(
    channel_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> VoiceTokenResponse:
    """Mint a short-lived LiveKit room token for a VOICE channel."""
    channel = await db.get(Channel, channel_id)
    if not channel:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Channel not found")
    await require_guild_member(db, channel.guild_id, current_user.id)
    if channel.type != "VOICE":
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Channel is not a VOICE channel")

    room_name = f"guild-{channel.guild_id}-chan-{channel.id}"
    now = datetime.now(timezone.utc)
    claims = {
        "iss": settings.livekit_api_key,
        "sub": str(current_user.id),
        "name": current_user.display_name,
        "iat": now,
        "exp": now + timedelta(minutes=10),
        "video": {"room": room_name, "roomJoin": True, "canPublish": True, "canSubscribe": True},
    }
    guild = await db.get(Guild, channel.guild_id)
    target_livekit_url = guild.voice_node_url if guild and guild.voice_node_url else settings.livekit_url
    token = jwt.encode(claims, settings.livekit_api_secret, algorithm="HS256")
    return VoiceTokenResponse(token=token, livekit_url=target_livekit_url, room_name=room_name)


@router.post("/webhooks/livekit")
async def livekit_webhook(
    request: Request,
    authorization: str | None = Header(default=None),
) -> dict[str, str]:
    """Verify signed LiveKit webhook and broadcast voice state updates."""
    raw_body = await request.body()
    if not authorization:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing LiveKit signature")

    expected = hmac.new(
        settings.livekit_api_secret.encode("utf-8"),
        raw_body,
        hashlib.sha256,
    ).hexdigest()
    provided = authorization.removeprefix("Bearer ").strip()
    if not hmac.compare_digest(expected, provided):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid LiveKit signature")

    payload = await request.json()
    guild_id_str = payload.get("guild_id")
    if guild_id_str:
        try:
            await broadcaster.publish_guild(
                UUID(guild_id_str),
                {"op": "VOICE_STATE_UPDATE", "data": payload},
            )
        except ValueError:
            pass
    return {"status": "ok"}


@router.post("/integrations/telegram/link", response_model=TelegramLinkResponse, status_code=status.HTTP_201_CREATED)
async def create_telegram_link(current_user: User = Depends(get_current_user)) -> TelegramLinkResponse:
    """Generate a one-time Telegram /start link code for the current user."""
    code = secrets.token_urlsafe(8)
    _tg_link_codes[code] = current_user.id
    return TelegramLinkResponse(
        code=code,
        bot_url=f"https://t.me/{settings.telegram_bot_username}?start={code}",
    )


@router.post("/webhooks/telegram")
async def telegram_webhook(
    request: Request,
    x_telegram_bot_api_secret_token: str | None = Header(default=None),
) -> PhoneDevResult:
    """Authorize a Telegram sender, deduplicate the update, and hand off /dev tasks."""
    if not x_telegram_bot_api_secret_token or not hmac.compare_digest(
        x_telegram_bot_api_secret_token, settings.telegram_webhook_secret
    ):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Telegram webhook secret")
    update = await request.json()
    # Backward-compatible local adapter contract used by existing integrations.
    # Real Telegram updates always include update_id/from/chat and take the
    # authenticated, deduplicated dispatcher path below.
    legacy_handler = getattr(request.app.state, "phone_dev_handler", None)
    if (
        legacy_handler is not None
        and isinstance(update, dict)
        and "update_id" not in update
        and isinstance(update.get("message"), dict)
        and isinstance(update["message"].get("text"), str)
    ):
        legacy_result = legacy_handler(update["message"]["text"].strip())
        if inspect.isawaitable(legacy_result):
            legacy_result = await legacy_result
        return legacy_result if isinstance(legacy_result, PhoneDevResult) else PhoneDevResult.model_validate(legacy_result)
    try:
        if not isinstance(update, dict):
            raise ValueError("Telegram update must be an object")
        update_id = update.get("update_id")
        if not isinstance(update_id, int):
            raise ValueError("Telegram update requires an integer update_id")
        sender_id, chat_id, task = parse_telegram_dev_command(update)
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    allowed_senders = settings.parsed_telegram_allowed_user_ids()
    if sender_id not in allowed_senders:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Telegram sender is not authorized")

    dispatcher = getattr(request.app.state, "telegram_dev_dispatcher", None)
    redis_client = getattr(request.app.state, "rate_limit_redis", None)
    if dispatcher is None or redis_client is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Phone-to-Dev runner is not configured",
        )

    dedupe_key = f"telegram:dev:update:{update_id}"
    reserved = await redis_client.set(dedupe_key, "processing", nx=True, ex=7 * 24 * 60 * 60)
    if not reserved:
        previous = await redis_client.get(dedupe_key)
        if previous and previous != b"processing" and previous != "processing":
            if isinstance(previous, bytes):
                previous = previous.decode("utf-8")
            try:
                return PhoneDevResult.model_validate_json(previous)
            except (ValueError, TypeError):
                pass
        return PhoneDevResult(status="processing", input_kind="text", intake_text=task)

    try:
        outcome = dispatcher(task=task, update_id=update_id, sender_id=sender_id, chat_id=chat_id)
        if inspect.isawaitable(outcome):
            outcome = await outcome
        result = outcome if isinstance(outcome, PhoneDevResult) else PhoneDevResult.model_validate(outcome)
        if result.status == "accepted" and (not result.run_id or not result.issue_url):
            raise ValueError("Runner must return the persisted run ID and GitHub Issue URL")
        cached_result = result.model_dump_json()
        await redis_client.set(dedupe_key, cached_result, ex=7 * 24 * 60 * 60)
        return result
    except Exception as exc:
        await redis_client.delete(dedupe_key)
        if isinstance(exc, HTTPException):
            raise
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="Phone-to-Dev runner could not accept the task",
        ) from exc
