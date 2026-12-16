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

- **Server roles:** `OWNER > ADMIN > MODERATOR > MEMBER`. The creator is the owner. Owners appoint admins; owners and admins manage server settings; moderators remove members and their messages. Admins can keep managing a server when its owner is unavailable.
- **Squad Member:** Joins via invite link in `< 15s`, chats in text channels, drops into voice rooms, uploads screenshots/files, and gets pinged on Telegram when away.

---

## 3. Functional Requirements & Acceptance Criteria

### FR-1: Authentication & Session Management — `partial`
- Users can register with email + username + password (Argon2id), log in, refresh tokens via HttpOnly cookie/rotating refresh token, and log out. (`done` in `src/webfront/auth.py`, `src/webfront/security.py`)
- Users can update their unique username, display name, and password in account settings; password changes verify the current password and revoke other refresh sessions. (`done` in `src/webfront/auth.py`)
- **AC-1.1 (`partial`):** Given valid credentials, `POST /api/v1/auth/login` returns a JWT access token and sets/rotates a revocable refresh token. **Discrepancy:** PRD specifies 15-min TTL, while `src/webfront/security.py` currently sets `ACCESS_TOKEN_TTL_SECONDS = 86400` (24 hours).
- **AC-1.2 (`done`):** Given a revoked or expired refresh token, `POST /api/v1/auth/refresh` returns `401 Unauthorized`.

### FR-7: User Discovery & Mentions — `partial`
- Authenticated users can search by unique username prefix using `GET /api/v1/users/search`; email addresses are not included in results.
- Selecting a result inserts `@username` into the message draft, and message views style username mentions.
- Friend requests and server-specific nicknames are future work.

### FR-2: Guilds, RBAC & Atomic Invites — `partial`
- Users can create a Guild (automatically assigned `OWNER` + default `#general` text channel + `Lounge` voice channel). (`done` in `src/webfront/guilds.py`)
- `OWNER`, `ADMIN`, and `MODERATOR` can generate invite codes with optional `max_uses` and `expires_at`. (`done`)
- Server visibility, password protection, member limits, member administration, and role hierarchy are implemented by migration `c7f14a8d92b1` and the guild settings endpoints/UI. (`done`)
- **AC-2.1 (`done`):** Given an invite with `max_uses=1`, two concurrent `POST /api/v1/invites/{code}/join` requests result in exactly one `200 OK` and one `409 Conflict` / `410 Gone`.
- **AC-2.2 (`done`):** Given a `MEMBER` user attempting to delete a channel or kick a user, the API returns `403 Forbidden`.

### FR-3: Text Channels, Real-Time Messaging & Backfill — `partial`
- Users can create/list channels (`TEXT` or `VOICE`) within a Guild. (`done` in `src/webfront/guilds.py`)
- Messages are sent via REST (`POST /api/v1/channels/{id}/messages`) with a `client_nonce` (UUID) and broadcast in real time over WebSocket via Redis Pub/Sub. (`done` in `src/webfront/messages.py`, `src/webfront/ws.py`)
- **AC-3.1 (`done`):** Given the same `(channel_id, author_id, client_nonce)` sent twice due to network retry, the server persists only one message and returns the existing record (`200`/`201` idempotent).
- **AC-3.2 (`done`):** Given a client that disconnects at `seq=42` and reconnects when channel `seq=47`, calling `GET /api/v1/channels/{id}/messages?after_seq=42` returns messages `43..47` in order with zero gaps.
- **AC-3.3 (`not started`):** Users can add/remove Unicode emoji reactions on messages. (`message_reactions` table/endpoints are not yet implemented in `src/webfront/models.py` or `messages.py`).

### FR-4: Media Attachments (S3 / Cloudflare R2) — `done`
- Users can request a presigned upload URL (`POST /api/v1/uploads/presign`) for allowlisted MIME types (`image/png`, `image/jpeg`, `image/webp`, `image/gif`, `application/pdf`, `text/plain`) up to 10MB, upload directly to R2/S3, and attach the `attachment_id` to a message. (`done` in `src/webfront/integrations.py`, `src/webfront/storage.py`)
- **AC-4.1 (`done`):** Given a disallowed MIME type or size > 10MB, `POST /api/v1/uploads/presign` returns `422 Unprocessable Entity`.

### FR-5: 1-Click Voice Channels (LiveKit) — `partial`
- Guild members can join a `VOICE` channel by requesting a short-lived LiveKit room token (`POST /api/v1/channels/{id}/voice/token`), with optional per-guild `voice_node_url` (`PATCH /api/v1/guilds/{id}/voice-node`). (`done` in `src/webfront/integrations.py`, `src/webfront/guilds.py`)
- LiveKit webhooks update active voice participants in Redis and broadcast `voice.state_updated` over WebSocket to all Guild members. (`partial`: webhook signature check is `done`, Redis participant state + WS broadcast is `partial`)
- **AC-5.1 (`done`):** Given a valid guild member, `POST /api/v1/channels/{id}/voice/token` returns a LiveKit JWT scoped to that channel room with `canPublish=true`, `canSubscribe=true`.
- **AC-5.2 (`done`):** Given a LiveKit webhook with an invalid signature, `POST /api/v1/webhooks/livekit` returns `401 Unauthorized`.

### FR-6: Telegram Notification Bridge — `partial`
- Users can generate a one-time link code (`POST /api/v1/integrations/telegram/link`) and send `/start <code>` to the Telegram bot to bind their `telegram_chat_id`. (`partial`: `src/webfront/integrations.py` uses in-memory `_tg_link_codes`; `telegram_links` ORM table is `not started`)
- Offline `@mentions` enqueue an async job that delivers a Telegram message with a deep-link to the channel. (`not started`)
- **AC-6.1 (`not started`):** Telegram delivery failures (`429`/`5xx`) retry asynchronously with exponential backoff + jitter and never block `POST /messages`.
- **Phone-to-Dev (`partial`, issue #76):** the signed webhook normalizes text and voice updates through a deterministic mock STT adapter; live Telegram delivery, STT provider calls, and worker execution remain `needs human`.

### FR-7: Issue-to-Production Agent Orchestrator — `partial` (Issue #75)
- Persist each run's current graph node, bounded retries, token/USD budgets, branch, and worktree in PostgreSQL; append timings, outcomes, usage, and approval evidence to the run event log. (`done` in `src/webfront/orchestrator.py` + migration `c361be1d74a2`)
- Execute the ordered graph `INTAKE -> PM_SPEC -> ARCHITECT_REVIEW -> DEV -> QA_SECURITY -> DEPLOY_DEV -> PR_EVIDENCE -> HUMAN_APPROVAL -> PROMOTE_PROD`. Adapters are injected for model, QA, and deployment providers; no provider secrets are stored in the run database. (`partial`: core graph and injectable handler boundaries are implemented; real agent/deploy adapters are not configured here)
- Reserve worst-case token/USD usage before metered calls, enforce a per-run retry cap, recover expired execution leases, and charge unreported reservations conservatively. (`done` in `src/webfront/orchestrator.py`)
- Keep production promotion inaccessible until a named human reviewer approves with a reason. Rejected runs are terminal. (`done` in the core state machine; host authentication of the approver identity remains an integration responsibility)
- Create/link GitHub issues, allocate issue-specific worktrees/branches, and create draft PRs that include `Closes #<issue>` and supplied QA evidence through the argv-only GitHub CLI adapter. (`partial`: adapter implemented; live GitHub calls depend on a valid `gh` login)
- **AC-7.1 (`done`):** State transitions, logs, token/cost budgets, retry handling, approval gating, migrations, issue/PR command construction, and branch path isolation have deterministic automated tests.
- **AC-7.2 (`partial`):** Live provider execution, deployment to DEV, GitHub PR creation, and production promotion remain unrun until configured in a real deployment.

---

## 4. Non-Functional Requirements (V1 Targets)

| Metric | Target | Status |
|--------|--------|--------|
| Frontend LCP | `< 1.5s` | `not started` (not yet measured in load/E2E suite) |
| Frontend INP | `< 100ms` | `not started` (not yet measured in load/E2E suite) |
| WS Message Fan-out Latency (p95) | `< 150ms` | `partial` (Redis Pub/Sub fan-out implemented; p95 load benchmark pending) |
| API Availability | `99.9%` with graceful degradation if LiveKit/R2/Telegram is degraded | `partial` (graceful degradation in `/readyz` and WS; prod deployment pending) |
| Security | TLS 1.2/1.3 everywhere, Argon2id, JWT + rotating refresh, per-IP/user rate limits, zero PII/secrets in logs | `partial` (Argon2id, JWT/refresh, rate limits, `gitleaks` are `done`; TLS/ingress is `not started`) |
| Observability | End-to-end `trace_id` across Next.js -> FastAPI -> Redis -> Postgres | `not started` |

---

## 5. Explicit V1 Non-Goals (Cut per CEO Review)
- 1:1 Direct Messages & Group DMs (`not started` — cut from V1)
- Threaded replies & Forum channels (`not started` — cut from V1; see Track B conflict in [competitors-and-track.md](../product/competitors-and-track.md))
- Custom emoji/sticker packs & Nitro-style themes (`not started` — cut from V1)
- 40-flag granular role permission bitmasks (`not started` — cut from V1; 3-tier RBAC `done`)
- Third-party Bot SDK / OAuth2 app marketplace (`not started` — cut from V1; see Track B conflict)
- Multi-stream (>4) video grids (`not started` — cut from V1; 1 screen share `done`)

---

## 6. Spec vs Code Discrepancies (Observed 2026-12-15)

| Item | Spec (`PRD` / `DATA_MODEL` / `ARCHITECTURE`) | Actual Code (`src/webfront/`) |
|---|---|---|
| Access token TTL | 15 minutes (`PRD.md` AC-1.1) | `ACCESS_TOKEN_TTL_SECONDS = 86400` (24h in `src/webfront/security.py`) |
| `guilds.voice_node_url` | Missing from `DATA_MODEL.md` (added to `DATA_MODEL.md` sync note) | Present in `src/webfront/models.py`, migration `b402d57c91a3`, and `openapi.yaml` |
| `message_reactions` | Specified in `PRD.md` AC-3.3 & `DATA_MODEL.md` | Not implemented in `src/webfront/models.py` or `messages.py` |
| `telegram_links` | Specified as DB table in `DATA_MODEL.md` | Not in `models.py`; `integrations.py` uses in-memory `_tg_link_codes` |
| `messages.edited_at`, `deleted_at` | Specified in `DATA_MODEL.md` | Not present in `src/webfront/models.py` |
| OpenTelemetry (`trace_id`) & PgBouncer | Specified in `PRD.md` & `ARCHITECTURE.md` | Not yet configured in `src/webfront/` or `docker-compose.yml` |
