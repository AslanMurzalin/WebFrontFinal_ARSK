# System Architecture Specification

**Version:** 1.0.0  
**Date:** 2026-12-10  
**OpenAPI Contract:** [openapi.yaml](./openapi.yaml)  
**Data Model:** [DATA_MODEL.md](./DATA_MODEL.md)

---

## 1. High-Level Topology

```
                        +---------------------------+
                        |   Next.js Web Client      |
                        |  (App Router, TS, Zustand)|
                        +---+----------+--------+---+
                            |          |        |
                  HTTPS REST|      WSS |        | WebRTC (SRTP)
                            v          v        v
                +------------------------+   +---------------+
                | NGINX / Ingress (TLS)  |   |  LiveKit SFU  |
                +-----------+------------+   +-------+-------+
                            |                        | Webhooks (HMAC)
                            v                        v
                +--------------------------------------------+
                |         FastAPI Application Pods           |
                |  (REST API + WS Gateway + OTel Tracing)    |
                +-----+-----------------+---------------+----+
                      |                 |               |
                      v                 v               v
             +----------------+  +-------------+  +----------------+
             |   PgBouncer    |  |    Redis    |  |  S3 / R2       |
             | -> PostgreSQL  |  | Pub/Sub +   |  | (Presigned URL)|
             +----------------+  | Queue + TTL |  +----------------+
                                 +------+------+
                                        |
                                        v
                              +-------------------+
                              | Async Worker      |
                              | (Telegram Bot API)|
                              +-------------------+
```

---

## 2. Component Responsibilities

### 2.1 Next.js Web Client (`frontend/`) — `partial`
- **State Management (`partial`):** Modular React hooks (`useVoiceRoom`, `useRealtimeMessages`) and decomposed UI components (`AuthForm`, `GuildRail`, `ChannelSidebar`, `ChatStage`); Zustand store split is `not started`.
- **Contract Safety (`done`):** Uses TypeScript types (`frontend/src/api/openapi.d.ts`) and typed `apiRequest` client (`frontend/src/api/client.ts`) generated from `docs/specs/openapi.yaml`.
- **Performance (`not started`):** Virtualized message list (`@tanstack/react-virtual`) is not yet integrated.
- **Resilience (`done`):** Tracks the contiguous `last_seq` for the active text channel via `SequenceTracker` (`frontend/src/app/realtime.mjs`). On WebSocket reconnect or a Redis subscriber recovery, the client requests `GET /channels/{id}/messages?after_seq=<last_seq>` and merges results by message id and sequence to fill missed messages without duplicates.

### 2.2 FastAPI Backend (`src/webfront/`) — `partial`
- **REST API (`done`):** Stateless HTTP handlers for auth, guilds, invites, channels, message writes, presigned uploads, and LiveKit token minting.
- **WebSocket Gateway (`/ws`) (`partial`):**
  - Authenticates via short-lived JWT (`AUTH` frame within 5s of connect). (`done`)
  - Keeps authenticated sockets grouped by Guild in the local process. One Redis pattern subscriber per process listens for `guild:*:events` and forwards each event only to locally connected sockets for that Guild. (`done`)
  - Publishes membership updates to `user:{user_id}:membership_events` so a user who joins a Guild through a different API process is added to the socket groups in every process. (`done`)
  - Client `PING`/`PONG` heartbeat implemented (`done`); server-side 45s idle drop is `partial`.
- **Async Worker (`not started`):** Consumes `queue:telegram_notifications` from Redis to deliver offline `@mention` alerts and Phone-to-Dev commands without blocking the API/WS event loop. Issue #76 currently provides the signed webhook plus deterministic text/voice mock-STT contract (`partial`).

### 2.3 PostgreSQL + PgBouncer — `partial`
- Forward-only zero-downtime Alembic migrations (`migrations/`). (`done`)
- PgBouncer transaction pooling for 1K–100K VU concurrency and Kubernetes pre-deploy Job. (`not started`)

### 2.4 Redis — `partial`
- **Pub/Sub (`done`):** Horizontal WebSocket event fan-out across FastAPI pods (`src/webfront/ws.py`).
- **Ephemeral State (`partial`):** Rate-limit buckets (`src/webfront/rate_limit.py`) are `done`; `presence:user:{id}`, `typing:{channel_id}:{user_id}`, and `voice:channel:{id}` are `not started`.
- **Idempotency Cache (`partial`):** DB unique constraint `(channel_id, author_id, client_nonce)` is `done` (`src/webfront/messages.py`); Redis `nonce:` short-circuit cache is `not started`.

---

## 3. WebSocket Event Protocol

All frames are JSON envelopes (`trace_id` propagation is `not started`):

```json
{
  "op": "MESSAGE_CREATE",
  "seq": 104,
  "channel_id": "0193f1a2-...",
  "trace_id": "4bf92f3577b34da6a3ce929d0e0e4736",
  "ts": "2026-12-10T15:00:00Z",
  "data": { }
}
```

### Client -> Server Operations
- `AUTH`: `{ "token": "<jwt>" }` (first frame within 5s of connect) — `done`
- `PING`: `{ "ts": 1733842800 }` — `done`
- `TYPING_START`: `{ "channel_id": "..." }` — `not started`
- `CHANNEL_SUBSCRIBE`: `{ "channel_id": "...", "after_seq": 100 }` — `not started` (backfill uses REST `after_seq`)

### Server -> Client Operations
- `READY`: `{ "user_id": "...", "guild_ids": [...] }` — `done`
- `PONG`: `{ "ts": 1733842800 }` — `done`
- `MESSAGE_CREATE`: New persisted message with monotonic `seq` — `done`
- `REACTION_ADD` / `REACTION_REMOVE`: Emoji reaction delta — `not started`
- `TYPING_START`: Ephemeral typing notification — `not started`
- `PRESENCE_UPDATE`: `{ "user_id": "...", "status": "online" | "offline" }` — `not started`
- `VOICE_STATE_UPDATE`: `{ "channel_id": "...", "participants": [...] }` — `partial`
- `RESYNC_REQUIRED`: Redis Pub/Sub recovered after a disconnect; the client backfills the active text channel from its last contiguous sequence. — `done`

---

## 4. External API Resilience & Security

| Integration | Timeout | Retry / Circuit Breaker | Security / Verification | Mock / Sandbox Mode | Status |
|---|---|---|---|---|---|
| **LiveKit** | 3s / 5s | 2x exp backoff + jitter; circuit breaker opens on 5 consecutive failures | JWT signed with API secret; webhook HMAC-SHA256 verification | `VOICE_PROVIDER=mock` | `partial` (JWT + webhook HMAC + mock `done`; circuit breaker `not started`) |
| **S3 / R2** | 3s | 2x exp backoff on presign; text chat unaffected if degraded | Presigned PUT scoped to exact key, MIME (`ALLOWED_MIME_TYPES`), and signed `ContentLength` (`<= 10 MiB` via `MAX_UPLOAD_BYTES`). Limitation: `put_object` presigned URLs bind exact `Content-Length` via SigV4 rather than a `content-length-range` policy (use `generate_presigned_post` if range policies are required). | `STORAGE_PROVIDER=mock` | `done` (boto3 S3/R2 + mock + bucket auto-init in `storage.py`) |
| **Telegram** | 5s | Async queue with exp backoff + jitter (max 5 attempts) | `X-Telegram-Bot-Api-Secret-Token` header verification | `TELEGRAM_PROVIDER=mock` | `partial` (webhook secret, link code, and Phone-to-Dev mock intake done; async queue worker/live bot/STT not started) |

---

## 5. Observability (OpenTelemetry) — `not started`
- Every incoming HTTP request and WebSocket frame extracts or generates a W3C `traceparent` (`trace_id`). (`not started`)
- Structured JSON logs include `timestamp`, `level`, `service`, `trace_id`, `user_id` (nullable), and `latency_ms`. (`not started`)
- **RED Metrics** (Rate, Errors, Duration) per route + WS connection/fan-out gauges exported via OTLP. (`partial`: minimal `/metrics` Prometheus `webfront_up` gauge `done`; OTLP RED metrics `not started`)

## 6. Issue-to-Production Orchestrator — `partial` (Issue #75)
- `src/webfront/orchestrator.py` owns a persisted graph of intake, PM/spec, architecture review, development, QA/security, DEV deployment, PR evidence, human approval, and production promotion nodes.
- `orchestrator_runs` stores current node, status, per-run retry/token/USD budgets, branch/worktree, and an expiring worker lease. `orchestrator_run_events` stores append-only stage outcomes, timings, token/cost deltas, errors, and approval/rejection evidence. Migration: `c361be1d74a2`.
- `UsageMeter.reserve()` must be called with a worst-case allowance before metered provider work, then `record()` settles actual usage. Unsettled reservations fail closed and are charged at the reservation ceiling. Retry count and run budgets are enforced before returning to a handler.
- `GitWorktreeManager` allocates a unique worktree below a configured root. `GitHubCli` uses argument arrays and the `gh` credential store to create/link issues and evidence-bearing draft PRs; no token is persisted in run records.
- Production is paused at `HUMAN_APPROVAL`. Approval requires a reviewer identity and reason; rejection ends the run. The host must authenticate that identity before calling the approval method.
- **Status:** core persistence, transitions, retries, budgets, leases, GitHub/worktree command construction, and approval gate are implemented and tested with SQLite/fakes. Real LLM provider adapters, DEV deployment credentials, live GitHub calls, and PROD promotion are `not run` / `needs human`.
