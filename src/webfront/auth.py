from datetime import datetime, timedelta, timezone
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator, model_validator
from sqlalchemy import or_, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from webfront.config import settings
from webfront.db import get_db
from webfront.models import RefreshToken, User
from webfront.rate_limit import auth_rate_limit
from webfront.security import (
    ACCESS_TOKEN_TTL_SECONDS,
    REFRESH_TOKEN_TTL_DAYS,
    create_access_token,
    decode_access_token,
    generate_refresh_token,
    hash_password,
    hash_refresh_token,
    verify_password,
)

router = APIRouter(prefix="/api/v1/auth", tags=["Auth"])
users_router = APIRouter(prefix="/api/v1/users", tags=["Users"])


class RegisterRequest(BaseModel):
    email: EmailStr
    username: str = Field(min_length=3, max_length=32, pattern=r"^[a-z0-9_.]+$")
    display_name: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=8)

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower()
        return value


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class UpdateProfileRequest(BaseModel):
    username: str | None = Field(default=None, min_length=3, max_length=32, pattern=r"^[a-z0-9_.]+$")
    display_name: str | None = Field(default=None, min_length=1, max_length=64)
    current_password: str | None = Field(default=None, min_length=8, max_length=128)
    new_password: str | None = Field(default=None, min_length=8, max_length=128)

    @field_validator("username", mode="before")
    @classmethod
    def normalize_username(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().lower().removeprefix("@")
        return value

    @field_validator("display_name", mode="before")
    @classmethod
    def trim_display_name(cls, value: object) -> object:
        return value.strip() if isinstance(value, str) else value

    @model_validator(mode="after")
    def require_both_password_fields(self) -> "UpdateProfileRequest":
        if bool(self.current_password) != bool(self.new_password):
            raise ValueError("Enter both current and new password to change the password")
        return self


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    username: str
    display_name: str
    avatar_url: str | None
    created_at: datetime


class UserSearchOut(BaseModel):
    id: UUID
    username: str
    display_name: str
    avatar_url: str | None


class AuthResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    expires_in: int = ACCESS_TOKEN_TTL_SECONDS
    user: UserOut


async def get_current_user(
    authorization: str | None = Header(default=None),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Authenticate caller from Bearer JWT and return the User record."""
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing bearer token")
    user_id = decode_access_token(authorization.removeprefix("Bearer ").strip())
    if not user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired token")
    user = await db.get(User, user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return user


def _set_refresh_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        "qazcord_refresh",
        token,
        httponly=True,
        secure=settings.app_env == "prod",
        samesite="lax",
        max_age=REFRESH_TOKEN_TTL_DAYS * 86400,
        path="/api/v1/auth",
    )


async def _issue_tokens(db: AsyncSession, user: User, response: Response) -> AuthResponse:
    raw_refresh, token_hash = generate_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            token_hash=token_hash,
            expires_at=datetime.now(timezone.utc) + timedelta(days=REFRESH_TOKEN_TTL_DAYS),
        )
    )
    await db.commit()
    _set_refresh_cookie(response, raw_refresh)
    return AuthResponse(
        access_token=create_access_token(user.id),
        user=UserOut.model_validate(user),
    )


@router.post("/register", response_model=AuthResponse, status_code=status.HTTP_201_CREATED)
async def register(
    payload: RegisterRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    _limit: None = Depends(auth_rate_limit("register", settings.auth_register_rate_limit)),
) -> AuthResponse:
    existing = await db.scalar(
        select(User).where(or_(User.email == payload.email.lower(), User.username == payload.username))
    )
    if existing:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email or username already exists")

    user = User(
        email=payload.email.lower(),
        username=payload.username,
        display_name=payload.display_name,
        password_hash=hash_password(payload.password),
    )
    db.add(user)
    try:
        await db.flush()
        return await _issue_tokens(db, user, response)
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email or username already exists",
        ) from exc


@router.post("/login", response_model=AuthResponse)
async def login(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
    _limit: None = Depends(auth_rate_limit("login", 5)),
) -> AuthResponse:
    user = await db.scalar(select(User).where(User.email == payload.email.lower()))
    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid credentials")
    return await _issue_tokens(db, user, response)


@router.post("/refresh", response_model=AuthResponse)
async def refresh(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
    _limit: None = Depends(auth_rate_limit("refresh", 10)),
) -> AuthResponse:
    raw_token = request.cookies.get("qazcord_refresh")
    if not raw_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing refresh token")
    token_hash = hash_refresh_token(raw_token)
    now = datetime.now(timezone.utc)
    claimed_user_id = await db.scalar(
        update(RefreshToken).where(
            RefreshToken.token_hash == token_hash,
            RefreshToken.revoked_at.is_(None),
            RefreshToken.expires_at > now,
        ).values(revoked_at=now).returning(RefreshToken.user_id)
    )
    if not claimed_user_id:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or expired refresh token")
    user = await db.get(User, claimed_user_id)
    if not user:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="User not found")
    return await _issue_tokens(db, user, response)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> Response:
    raw_token = request.cookies.get("qazcord_refresh")
    if raw_token:
        token_hash = hash_refresh_token(raw_token)
        record = await db.scalar(
            select(RefreshToken).where(
                RefreshToken.token_hash == token_hash,
                RefreshToken.user_id == current_user.id,
            )
        )
        if record and record.revoked_at is None:
            record.revoked_at = datetime.now(timezone.utc)
            await db.commit()
    response.delete_cookie(
        "qazcord_refresh",
        path="/api/v1/auth",
        httponly=True,
        secure=settings.app_env == "prod",
        samesite="lax",
    )
    response.status_code = status.HTTP_204_NO_CONTENT
    return response


@router.get("/me", response_model=UserOut)
async def me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(current_user)


@router.patch("/me", response_model=UserOut)
async def update_me(
    payload: UpdateProfileRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> UserOut:
    values = payload.model_dump(exclude_unset=True)
    if "username" in values and values["username"]:
        existing = await db.scalar(select(User.id).where(User.username == values["username"], User.id != current_user.id))
        if existing:
            raise HTTPException(status_code=409, detail="Username is already taken")
        current_user.username = values["username"]
    if "display_name" in values and values["display_name"] is not None:
        current_user.display_name = values["display_name"]
    if values.get("current_password") and values.get("new_password"):
        if not verify_password(values["current_password"], current_user.password_hash):
            raise HTTPException(status_code=400, detail="Current password is incorrect")
        current_user.password_hash = hash_password(values["new_password"])
        refresh_update = update(RefreshToken).where(
            RefreshToken.user_id == current_user.id,
            RefreshToken.revoked_at.is_(None),
        )
        current_refresh = request.cookies.get("qazcord_refresh")
        if current_refresh:
            refresh_update = refresh_update.where(RefreshToken.token_hash != hash_refresh_token(current_refresh))
        await db.execute(refresh_update.values(revoked_at=datetime.now(timezone.utc)))
    try:
        await db.commit()
    except IntegrityError as exc:
        await db.rollback()
        raise HTTPException(status_code=409, detail="Username is already taken") from exc
    await db.refresh(current_user)
    return UserOut.model_validate(current_user)


@users_router.get("/search", response_model=list[UserSearchOut])
async def search_users(
    q: str = Query(min_length=2, max_length=33),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _limit: None = Depends(auth_rate_limit("user-search", 60)),
) -> list[UserSearchOut]:
    username_prefix = q.strip().lower().removeprefix("@")
    if len(username_prefix) < 2:
        raise HTTPException(status_code=422, detail="Search for at least 2 username characters")
    escaped_prefix = username_prefix.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    rows = await db.scalars(
        select(User)
        .where(User.id != current_user.id, User.username.ilike(f"{escaped_prefix}%", escape="\\"))
        .order_by(User.username.asc())
        .limit(20)
    )
    return [UserSearchOut(id=user.id, username=user.username, display_name=user.display_name, avatar_url=user.avatar_url)
            for user in rows]
