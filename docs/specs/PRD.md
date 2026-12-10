# Product Requirements Document (PRD) — V1 Walking Skeleton

**Version:** 1.0.0  
**Date:** 2026-12-10  
**Status:** Draft (Aligned with `gstack` reviews)  
**Inputs:** [office-hours.md](../product/office-hours.md), [ceo-review.md](../product/ceo-review.md), [design-review.md](../product/design-review.md), [eng-review.md](../product/eng-review.md)

---

## 1. Product Overview

A **lightweight, always-available community & voice hub** designed as a fast, low-memory alternative to Discord for KZ/CIS student squads, dev teams, and gaming communities.

### Core Value Proposition
1. **Zero-Bloat Web Client:** Fast initial load (`LCP < 1.5s`, `< 50MB` DOM memory via virtualized message lists).
2. **Resilient Real-Time Messaging:** WebSocket gateway with monotonic channel sequence numbers (`seq`), optimistic UI, idempotent sends (`client_nonce`), and automatic gapless backfill on reconnect.
3. **1-Click Adaptive Voice (LiveKit):** Instant WebRTC voice rooms with low-bitrate fallback and live participant presence.
4. **Telegram Continuity Bridge:** Link a Telegram account to receive offline `@mention` alerts with deep-links back into the exact channel.

---

## 2. Target Personas (V1)

- **Squad Lead / Admin:** Creates a Guild, sets up text/voice channels, shares a 1-click invite link in Telegram/WhatsApp, moderates members (`OWNER` / `MODERATOR`).
- **Squad Member:** Joins via invite link in `< 15s`, chats in text channels, drops into voice rooms, uploads screenshots/files, and gets pinged on Telegram when away.

---

## 3. Functional Requirements & Acceptance Criteria

### FR-1: Authentication & Session Management
- Users can register with email + username + password (Argon2id), log in, refresh tokens via HttpOnly cookie/rotating refresh token, and log out.
- **AC-1.1:** Given valid credentials, `POST /api/v1/auth/login` returns a 15-min JWT access token and sets/rotates a revocable refresh token.
- **AC-1.2:** Given a revoked or expired refresh token, `POST /api/v1/auth/refresh` returns `401 Unauthorized`.

### FR-2: Guilds, RBAC & Atomic Invites
- Users can create a Guild (automatically assigned `OWNER` + default `#general` text channel + `Lounge` voice channel).
- `OWNER` and `MODERATOR` can generate invite codes with optional `max_uses` and `expires_at`.
- **AC-2.1:** Given an invite with `max_uses=1`, two concurrent `POST /api/v1/invites/{code}/join` requests result in exactly one `200 OK` and one `409 Conflict` / `410 Gone`.
- **AC-2.2:** Given a `MEMBER` user attempting to delete a channel or kick a user, the API returns `403 Forbidden`.

### FR-3: Text Channels, Real-Time Messaging & Backfill
- Users can create/list channels (`TEXT` or `VOICE`) within a Guild.
- Messages are sent via REST (`POST /api/v1/channels/{id}/messages`) with a `client_nonce` (UUIDv7) and broadcast in real time over WebSocket via Redis Pub/Sub.
- **AC-3.1:** Given the same `(channel_id, author_id, client_nonce)` sent twice due to network retry, the server persists only one message and returns the existing record (`200`/`201` idempotent).
- **AC-3.2:** Given a client that disconnects at `seq=42` and reconnects when channel `seq=47`, calling `GET /api/v1/channels/{id}/messages?after_seq=42` returns messages `43..47` in order with zero gaps.
- **AC-3.3:** Users can add/remove Unicode emoji reactions on messages.

### FR-4: Media Attachments (S3 / Cloudflare R2)
- Users can request a presigned upload URL (`POST /api/v1/uploads/presign`) for allowlisted MIME types (`image/png`, `image/jpeg`, `image/webp`, `image/gif`, `application/pdf`, `text/plain`) up to 10MB, upload directly to R2/S3, and attach the `attachment_id` to a message.
- **AC-4.1:** Given a disallowed MIME type or size > 10MB, `POST /api/v1/uploads/presign` returns `422 Unprocessable Entity`.

### FR-5: 1-Click Voice Channels (LiveKit)
- Guild members can join a `VOICE` channel by requesting a short-lived LiveKit room token (`POST /api/v1/channels/{id}/voice/token`).
- LiveKit webhooks update active voice participants in Redis and broadcast `voice.state_updated` over WebSocket to all Guild members.
- **AC-5.1:** Given a valid guild member, `POST /api/v1/channels/{id}/voice/token` returns a LiveKit JWT scoped to that channel room with `canPublish=true`, `canSubscribe=true`.
- **AC-5.2:** Given a LiveKit webhook with an invalid signature, `POST /api/v1/webhooks/livekit` returns `401 Unauthorized`.

### FR-6: Telegram Notification Bridge
- Users can generate a one-time link code (`POST /api/v1/integrations/telegram/link`) and send `/start <code>` to the Telegram bot to bind their `telegram_chat_id`.
- Offline `@mentions` enqueue an async job that delivers a Telegram message with a deep-link to the channel.
- **AC-6.1:** Telegram delivery failures (`429`/`5xx`) retry asynchronously with exponential backoff + jitter and never block `POST /messages`.

---

## 4. Non-Functional Requirements (V1 Targets)

| Metric | Target |
|--------|--------|
| Frontend LCP | `< 1.5s` |
| Frontend INP | `< 100ms` |
| WS Message Fan-out Latency (p95) | `< 150ms` |
| API Availability | `99.9%` with graceful degradation if LiveKit/R2/Telegram is degraded |
| Security | TLS 1.2/1.3 everywhere, Argon2id, JWT + rotating refresh, per-IP/user rate limits, zero PII/secrets in logs |
| Observability | End-to-end `trace_id` across Next.js -> FastAPI -> Redis -> Postgres |

---

## 5. Explicit V1 Non-Goals (Cut per CEO Review)
- 1:1 Direct Messages & Group DMs
- Threaded replies & Forum channels
- Custom emoji/sticker packs & Nitro-style themes
- 40-flag granular role permission bitmasks
- Third-party Bot SDK / OAuth2 app marketplace
- Multi-stream (>4) video grids
