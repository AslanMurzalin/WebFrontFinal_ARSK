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

### `users`
- `id` `UUID PRIMARY KEY` (UUIDv7)
- `email` `TEXT UNIQUE NOT NULL`
- `username` `TEXT UNIQUE NOT NULL` (3–32 chars, `[a-z0-9_.]`)
- `display_name` `TEXT NOT NULL`
- `password_hash` `TEXT NOT NULL` (Argon2id)
- `avatar_url` `TEXT NULL`
- `created_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`

### `refresh_tokens`
- `id` `UUID PRIMARY KEY`
- `user_id` `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
- `token_hash` `TEXT UNIQUE NOT NULL` (SHA-256 of opaque token)
- `expires_at` `TIMESTAMPTZ NOT NULL`
- `revoked_at` `TIMESTAMPTZ NULL`
- `created_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`
- Index: `(user_id, revoked_at)`

### `guilds`
- `id` `UUID PRIMARY KEY`
- `name` `TEXT NOT NULL` (2–64 chars)
- `owner_id` `UUID NOT NULL REFERENCES users(id)`
- `icon_url` `TEXT NULL`
- `created_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`

### `guild_members`
- `guild_id` `UUID NOT NULL REFERENCES guilds(id) ON DELETE CASCADE`
- `user_id` `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
- `role` `TEXT NOT NULL CHECK (role IN ('OWNER', 'MODERATOR', 'MEMBER'))`
- `joined_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`
- `PRIMARY KEY (guild_id, user_id)`
- Index: `(user_id)`

### `invites`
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

### `channels`
- `id` `UUID PRIMARY KEY`
- `guild_id` `UUID NOT NULL REFERENCES guilds(id) ON DELETE CASCADE`
- `name` `TEXT NOT NULL` (1–48 chars)
- `type` `TEXT NOT NULL CHECK (type IN ('TEXT', 'VOICE'))`
- `topic` `TEXT NULL`
- `position` `INT NOT NULL DEFAULT 0`
- `next_seq` `BIGINT NOT NULL DEFAULT 0` (monotonic per-channel sequence counter)
- `created_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`
- Index: `(guild_id, position)`

### `messages`
- `id` `UUID PRIMARY KEY` (UUIDv7)
- `channel_id` `UUID NOT NULL REFERENCES channels(id) ON DELETE CASCADE`
- `author_id` `UUID NOT NULL REFERENCES users(id)`
- `seq` `BIGINT NOT NULL` (assigned atomically via `UPDATE channels SET next_seq = next_seq + 1 WHERE id = :cid RETURNING next_seq`)
- `client_nonce` `UUID NOT NULL`
- `content` `TEXT NOT NULL` (1–4000 chars, or empty if attachments present)
- `reply_to_id` `UUID NULL REFERENCES messages(id) ON DELETE SET NULL`
- `edited_at` `TIMESTAMPTZ NULL`
- `deleted_at` `TIMESTAMPTZ NULL` (soft delete for audit/UI tombstone)
- `created_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`
- **Constraints & Indexes:**
  - `UNIQUE (channel_id, seq)`
  - `UNIQUE (channel_id, author_id, client_nonce)` (idempotency guarantee)
  - `INDEX idx_messages_channel_seq ON messages (channel_id, seq DESC)`

### `message_reactions`
- `message_id` `UUID NOT NULL REFERENCES messages(id) ON DELETE CASCADE`
- `user_id` `UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE`
- `emoji` `TEXT NOT NULL` (Unicode grapheme)
- `created_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`
- `PRIMARY KEY (message_id, user_id, emoji)`

### `attachments`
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

### `telegram_links`
- `user_id` `UUID PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE`
- `telegram_chat_id` `BIGINT UNIQUE NOT NULL`
- `telegram_username` `TEXT NULL`
- `linked_at` `TIMESTAMPTZ NOT NULL DEFAULT now()`

---

## 3. Redis Keyspace

| Key Pattern | Type | TTL | Purpose |
|-------------|------|-----|---------|
| `guild:{guild_id}:events` | Pub/Sub | — | Real-time WS event fan-out |
| `presence:user:{user_id}` | String | 60s | Online status heartbeat |
| `typing:{channel_id}:{user_id}` | String | 5s | Ephemeral typing indicator |
| `voice:channel:{channel_id}` | Hash (`user_id -> json`) | 300s | Active LiveKit participants |
| `tg:link_code:{code}` | String (`user_id`) | 600s | One-time Telegram `/start` binding code |
| `ratelimit:{scope}:{id}` | String / ZSET | 60s | Sliding-window rate limiter |
| `queue:telegram_notifications` | List / Stream | — | Async Telegram notification jobs |

---

## 4. Migration Policy
- **Forward-Only Zero-Downtime Migrations:** Managed via Alembic (`alembic/versions/`).
- No destructive `DROP COLUMN` / `DROP TABLE` in the same release as code reading them (expand-and-contract pattern).
- Migrations run as a Kubernetes pre-deploy Job before rolling out new FastAPI pods.
