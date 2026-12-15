# Data Model Specification

**Version:** 1.0.0  
**Date:** 2026-12-10  
**Database:** PostgreSQL 16+ (via PgBouncer transaction pooling)  
**Cache / PubSub:** Redis 7+

---

## 1. Entity Relationship Overview

```
users 1---* refresh_tokens
users 1---0..1 telegram_links
users 1---* guild_members *---1 guilds
guilds 1---* invites
guilds 1---* channels
channels 1---* messages *---1 users (author)
messages 1---* message_reactions *---1 users
messages 1---* attachments
```

---

## 2. PostgreSQL Tables & Constraints

### `users` — `done` (`src/webfront/models.py`)
- `id` `UUID PRIMARY KEY` (UUIDv4 in `models.py`; spec originally suggested UUIDv7)
- `email` `TEXT UNIQUE NOT NULL`
- `username` `TEXT UNIQUE NOT NULL` (3–32 chars, `[a-z0-9_.]`)
- `display_name` `TEXT NOT NULL`
- `password_hash` `TEXT NOT NULL` (Argon2id)
- `avatar_url` `TEXT NULL`
- `created_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`

### `refresh_tokens` — `done` (`src/webfront/models.py`)
- `id` `UUID PRIMARY KEY`
- `user_id` `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
- `token_hash` `TEXT UNIQUE NOT NULL` (SHA-256 of opaque token)
- `expires_at` `TIMESTAMPTZ NOT NULL`
- `revoked_at` `TIMESTAMPTZ NULL`
- `created_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`
- Index: `(user_id, revoked_at)`

### `guilds` — `done` (`src/webfront/models.py`, migrations `b402d57c91a3`, `c7f14a8d92b1`)
- `id` `UUID PRIMARY KEY`
- `name` `TEXT NOT NULL` (2–64 chars)
- `owner_id` `UUID NOT NULL REFERENCES users(id)`
- `icon_url` `TEXT NULL`
- `voice_node_url` `TEXT NULL` *(added in code & Alembic migration `b402d57c91a3` for BYO Voice Nodes; synced to spec)*
- `is_public` `BOOLEAN NOT NULL DEFAULT true`
- `password_hash` `TEXT NULL` *(Argon2 hash; plaintext is never returned)*
- `member_limit` `INT NULL CHECK (member_limit >= 2)`
- `created_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`

### `guild_members` — `done` (`src/webfront/models.py`)
- `guild_id` `UUID NOT NULL REFERENCES guilds(id) ON DELETE CASCADE`
- `user_id` `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
- `role` `TEXT NOT NULL` with application-enforced values `OWNER`, `ADMIN`, `MODERATOR`, `MEMBER`
- Rank order: `OWNER > ADMIN > MODERATOR > MEMBER`; the owner appoints admins, owners/admins manage server settings, and moderators can remove members and their messages.
- `joined_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`
- `PRIMARY KEY (guild_id, user_id)`
- Index: `(user_id)`

### `invites` — `done` (`src/webfront/models.py`)
- `code` `TEXT PRIMARY KEY` (8-char URL-safe base62)
- `guild_id` `UUID NOT NULL REFERENCES guilds(id) ON DELETE CASCADE`
- `creator_id` `UUID NOT NULL REFERENCES users(id)`
- `max_uses` `INT NULL CHECK (max_uses > 0)`
- `uses_count` `INT NOT NULL DEFAULT 0`
- `expires_at` `TIMESTAMPTZ NULL`
- `created_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Atomic Redemption Query:**
  ```sql
  UPDATE invites
  SET uses_count = uses_count + 1
  WHERE code = :code
    AND (max_uses IS NULL OR uses_count < max_uses)
    AND (expires_at IS NULL OR expires_at > now())
  RETURNING guild_id;
  ```

### `channels` — `done` (`src/webfront/models.py`)
- `id` `UUID PRIMARY KEY`
- `guild_id` `UUID NOT NULL REFERENCES guilds(id) ON DELETE CASCADE`
- `name` `TEXT NOT NULL` (1–48 chars)
- `type` `TEXT NOT NULL CHECK (type IN ('TEXT', 'VOICE'))`
- `topic` `TEXT NULL`
- `position` `INT NOT NULL DEFAULT 0`
- `next_seq` `BIGINT NOT NULL DEFAULT 0` (monotonic per-channel sequence counter)
- `created_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`
- Index: `(guild_id, position)`

### `messages` — `partial` (`src/webfront/models.py`)
- `id` `UUID PRIMARY KEY`
- `channel_id` `UUID NOT NULL REFERENCES channels(id) ON DELETE CASCADE`
- `author_id` `UUID NOT NULL REFERENCES users(id)`
- `seq` `BIGINT NOT NULL` (assigned atomically via `UPDATE channels SET next_seq = next_seq + 1 WHERE id = :cid RETURNING next_seq`)
- `client_nonce` `UUID NOT NULL`
- `content` `TEXT NOT NULL` (1–4000 chars, or empty if attachments present)
- `reply_to_id` `UUID NULL REFERENCES messages(id) ON DELETE SET NULL`
- `edited_at` `TIMESTAMPTZ NULL` — `not started` *(not in `src/webfront/models.py`)*
- `deleted_at` `TIMESTAMPTZ NULL` (soft delete for audit/UI tombstone) — `not started` *(not in `src/webfront/models.py`)*
- `created_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Constraints & Indexes:**
  - `UNIQUE (channel_id, seq)`
  - `UNIQUE (channel_id, author_id, client_nonce)` (idempotency guarantee)
  - `INDEX idx_messages_channel_seq ON messages (channel_id, seq DESC)`

### `message_reactions` — `not started` *(not in `src/webfront/models.py`)*
- `message_id` `UUID NOT NULL REFERENCES messages(id) ON DELETE CASCADE`
- `user_id` `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
- `emoji` `TEXT NOT NULL` (Unicode grapheme)
- `created_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`
- `PRIMARY KEY (message_id, user_id, emoji)`

### `attachments` — `done` (`src/webfront/models.py`)
- `id` `UUID PRIMARY KEY`
- `channel_id` `UUID NOT NULL REFERENCES channels(id) ON DELETE CASCADE`
- `message_id` `UUID NULL REFERENCES messages(id) ON DELETE CASCADE`
- `uploader_id` `UUID NOT NULL REFERENCES users(id)`
- `object_key` `TEXT UNIQUE NOT NULL`
- `filename` `TEXT NOT NULL`
- `content_type` `TEXT NOT NULL`
- `size_bytes` `BIGINT NOT NULL CHECK (size_bytes > 0 AND size_bytes <= 10485760)`
- `created_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`
- Index: `(message_id)`

### `telegram_links` — `not started` *(not in `src/webfront/models.py`; `integrations.py` uses in-memory `_tg_link_codes`)*
- `user_id` `UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE`
- `telegram_chat_id` `BIGINT UNIQUE NOT NULL`
- `telegram_username` `TEXT NULL`
- `linked_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`

---

## 3. Redis Keyspace

| Key Pattern | Type | TTL | Purpose | Status |
|-------------|------|-----|---------|--------|
| `guild:{guild_id}:events` | Pub/Sub | — | Real-time WS event fan-out | `done` |
| `presence:user:{user_id}` | String | 60s | Online status heartbeat | `not started` |
| `typing:{channel_id}:{user_id}` | String | 5s | Ephemeral typing indicator | `not started` |
| `voice:channel:{channel_id}` | Hash (`user_id -> json`) | 300s | Active LiveKit participants | `not started` |
| `tg:link_code:{code}` | String (`user_id`) | 600s | One-time Telegram `/start` binding code | `not started` (in-memory `_tg_link_codes`) |
| `ratelimit:{scope}:{id}` | String / ZSET | 60s | Sliding-window rate limiter | `done` (`src/webfront/rate_limit.py`) |
| `queue:telegram_notifications` | List / Stream | — | Async Telegram notification jobs | `not started` |

---

## 4. Migration Policy — `partial`
- **Forward-Only Zero-Downtime Migrations:** Managed via Alembic (`migrations/versions/`). (`done`)
- No destructive `DROP COLUMN` / `DROP TABLE` in the same release as code reading them (expand-and-contract pattern). (`done`)
- Migrations run as a Kubernetes pre-deploy Job before rolling out new FastAPI pods. (`not started` — currently run via CI/manual `alembic upgrade head`)
