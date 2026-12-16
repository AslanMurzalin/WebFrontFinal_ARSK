import asyncio
from collections.abc import AsyncGenerator
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from webfront.db import Base, get_db
from webfront.main import app


@pytest.fixture()
def client() -> AsyncGenerator[TestClient, None]:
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
        asyncio.run(engine.dispose())


def _register(client: TestClient, email: str, username: str) -> str:
    response = client.post(
        "/api/v1/auth/register",
        json={"email": email, "username": username, "display_name": username, "password": "password123"},
    )
    assert response.status_code == 201
    return response.json()["access_token"]


def _headers(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def test_private_guild_settings_and_password_join(client: TestClient) -> None:
    owner = _register(client, "settings-owner@example.kz", "settings_owner")
    member = _register(client, "settings-member@example.kz", "settings_member")
    owner_headers = _headers(owner)
    member_headers = _headers(member)

    created = client.post(
        "/api/v1/guilds",
        json={"name": "Private room", "is_public": False, "password": "server-pass-123", "member_limit": 2},
        headers=owner_headers,
    )
    assert created.status_code == 201
    guild = created.json()
    guild_id = guild["id"]
    assert guild["has_password"] is True
    assert "password" not in guild and "password_hash" not in guild

    wrong_password = client.post(
        f"/api/v1/invites/not-a-code/join", json={"password": "wrong"}, headers=member_headers
    )
    assert wrong_password.status_code == 404

    invite = client.post(f"/api/v1/guilds/{guild_id}/invites", headers=owner_headers).json()
    denied = client.post(
        f"/api/v1/invites/{invite['code']}/join", json={"password": "wrong-pass"}, headers=member_headers
    )
    assert denied.status_code == 403
    joined = client.post(
        f"/api/v1/invites/{invite['code']}/join", json={"password": "server-pass-123"}, headers=member_headers
    )
    assert joined.status_code == 200

    full_user = _register(client, "settings-full@example.kz", "settings_full")
    full = client.post(
        f"/api/v1/invites/{invite['code']}/join", json={"password": "server-pass-123"}, headers=_headers(full_user)
    )
    assert full.status_code == 409
    updated = client.patch(
        f"/api/v1/guilds/{guild_id}/settings",
        json={"name": "Renamed room", "password": "new-server-pass", "member_limit": 3},
        headers=owner_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Renamed room"
    assert updated.json()["has_password"] is True
    assert "password_hash" not in updated.json()
    assert client.get(f"/api/v1/guilds/{guild_id}/members", headers=member_headers).status_code == 403


def test_public_servers_cannot_keep_or_require_a_password(client: TestClient) -> None:
    owner = _register(client, "public-owner@example.kz", "public_owner")
    member = _register(client, "public-member@example.kz", "public_member")
    owner_headers = _headers(owner)
    member_headers = _headers(member)

    rejected_creation = client.post(
        "/api/v1/guilds",
        json={"name": "Public", "is_public": True, "password": "must-not-work"},
        headers=owner_headers,
    )
    assert rejected_creation.status_code == 422

    guild = client.post("/api/v1/guilds", json={"name": "Open room"}, headers=owner_headers).json()
    guild_id = guild["id"]
    private = client.patch(
        f"/api/v1/guilds/{guild_id}/settings",
        json={"is_public": False, "password": "temporary-password"},
        headers=owner_headers,
    )
    assert private.status_code == 200
    public = client.patch(
        f"/api/v1/guilds/{guild_id}/settings", json={"is_public": True}, headers=owner_headers
    )
    assert public.status_code == 200
    assert public.json()["has_password"] is False
    invite = client.post(f"/api/v1/guilds/{guild_id}/invites", headers=owner_headers).json()
    assert client.post(f"/api/v1/invites/{invite['code']}/join", headers=member_headers).status_code == 200

def test_role_hierarchy_and_member_message_moderation(client: TestClient) -> None:
    owner = _register(client, "roles-owner@example.kz", "roles_owner")
    admin = _register(client, "roles-admin@example.kz", "roles_admin")
    moderator = _register(client, "roles-mod@example.kz", "roles_mod")
    member = _register(client, "roles-member@example.kz", "roles_member")
    owner_headers, admin_headers = _headers(owner), _headers(admin)
    mod_headers, member_headers = _headers(moderator), _headers(member)
    guild = client.post("/api/v1/guilds", json={"name": "Roles"}, headers=owner_headers).json()
    guild_id = guild["id"]
    invite = client.post(f"/api/v1/guilds/{guild_id}/invites", headers=owner_headers).json()["code"]
    for token in (admin, moderator, member):
        assert client.post(f"/api/v1/invites/{invite}/join", headers=_headers(token)).status_code == 200
    members = client.get(f"/api/v1/guilds/{guild_id}/members", headers=owner_headers).json()
    member_ids = {entry["username"]: entry["user_id"] for entry in members}

    assert client.patch(
        f"/api/v1/guilds/{guild_id}/members/{member_ids['roles_admin']}/role",
        json={"role": "ADMIN"}, headers=owner_headers,
    ).status_code == 200
    assert client.patch(
        f"/api/v1/guilds/{guild_id}/members/{member_ids['roles_mod']}/role",
        json={"role": "MODERATOR"}, headers=admin_headers,
    ).status_code == 200
    assert client.patch(
        f"/api/v1/guilds/{guild_id}/members/{member_ids['roles_owner']}/role",
        json={"role": "MEMBER"}, headers=admin_headers,
    ).status_code == 403

    general = client.get(f"/api/v1/guilds/{guild_id}/channels", headers=owner_headers).json()[0]["id"]
    message = client.post(
        f"/api/v1/channels/{general}/messages",
        json={"client_nonce": str(uuid4()), "content": "remove this"},
        headers=member_headers,
    ).json()
    assert client.delete(
        f"/api/v1/guilds/{guild_id}/members/{member_ids['roles_admin']}", headers=mod_headers
    ).status_code == 403
    assert client.delete(
        f"/api/v1/guilds/{guild_id}/members/{member_ids['roles_member']}", headers=mod_headers
    ).status_code == 204
    assert client.delete(
        f"/api/v1/guilds/{guild_id}/messages/{message['id']}", headers=mod_headers
    ).status_code == 204


def test_account_settings_unique_username_search_and_password_change(client: TestClient) -> None:
    first_token = _register(client, "account-first@example.kz", "asex")
    second_token = _register(client, "account-second@example.kz", "asex_two")
    first_headers = _headers(first_token)
    second_headers = _headers(second_token)

    updated = client.patch(
        "/api/v1/auth/me",
        json={"username": "@NewHandle", "display_name": "New Display"},
        headers=first_headers,
    )
    assert updated.status_code == 200
    assert updated.json()["username"] == "newhandle"
    assert updated.json()["display_name"] == "New Display"

    duplicate = client.patch(
        "/api/v1/auth/me", json={"username": "@ASEX_TWO"}, headers=first_headers
    )
    assert duplicate.status_code == 409

    found = client.get("/api/v1/users/search?q=%40new", headers=second_headers)
    assert found.status_code == 200
    assert [item["username"] for item in found.json()] == ["newhandle"]
    assert "email" not in found.json()[0]
    assert client.get("/api/v1/users/search?q=new", headers=first_headers).json() == []

    wrong_current_password = client.patch(
        "/api/v1/auth/me",
        json={"current_password": "wrongpassword", "new_password": "updated-password"},
        headers=first_headers,
    )
    assert wrong_current_password.status_code == 400
    changed_password = client.patch(
        "/api/v1/auth/me",
        json={"current_password": "password123", "new_password": "updated-password"},
        headers=first_headers,
    )
    assert changed_password.status_code == 200
    assert client.post(
        "/api/v1/auth/login", json={"email": "account-first@example.kz", "password": "password123"}
    ).status_code == 401
    assert client.post(
        "/api/v1/auth/login", json={"email": "account-first@example.kz", "password": "updated-password"}
    ).status_code == 200
