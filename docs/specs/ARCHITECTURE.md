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

### 2.1 Next.js Web Client (`frontend/`)
- **State Management:** Zustand stores split by domain (`authStore`, `guildStore`, `channelStore`, `messageStore`, `voiceStore`, `connectionStore`).
- **Contract Safety:** Uses TypeScript types & fetch client auto-generated from `docs/specs/openapi.yaml`.
- **Performance:** Virtualized message list (`@tanstack/react-virtual`) to keep DOM nodes constant regardless of channel history length.
- **Resilience:** Tracks the contiguous `last_seq` for the active text channel. On WebSocket reconnect or a Redis subscriber recovery, the client requests `GET /channels/{id}/messages?after_seq=<last_seq>` and merges results by message id and sequence to fill missed messages without duplicates.

### 2.2 FastAPI Backend (`src/` / `backend/`)
- **REST API:** Stateless HTTP handlers for auth, guilds, invites, channels, message writes, presigned uploads, and LiveKit token minting.
- **WebSocket Gateway (`/ws`):**
  - Authenticates via short-lived JWT (`Authorization` header or initial `AUTH` frame—never logged in URLs).
  - Keeps authenticated sockets grouped by Guild in the local process. One Redis pattern subscriber per process listens for `guild:*:events` and forwards each event only to locally connected sockets for that Guild.
  - Publishes membership updates to `user:{user_id}:membership_events` so a user who joins a Guild through a different API process is added to the socket groups in every process.
  - Enforces 30s heartbeat (`PING`/`PONG`); drops dead connections after 45s.
- **Async Worker:** Consumes `queue:telegram_notifications` from Redis to deliver offline `@mention` alerts and Phone-to-Dev commands without blocking the API/WS event loop.

### 2.3 PostgreSQL + PgBouncer
- Transaction-pooled via PgBouncer for 1K–100K VU concurrency.
- Forward-only zero-downtime Alembic migrations run as a pre-deploy Kubernetes Job.

### 2.4 Redis
- **Pub/Sub:** Horizontal WebSocket event fan-out across FastAPI pods.
- **Ephemeral State:** Online presence (`presence:user:{id}` with 60s TTL), typing indicators (`typing:{channel_id}:{user_id}` with 5s TTL), voice room participants (`voice:channel:{id}`), and rate-limit buckets.
- **Idempotency Cache:** Short-lived `nonce:{channel_id}:{user_id}:{client_nonce}` keys backed by DB unique constraint.

---

## 3. WebSocket Event Protocol

All frames are JSON envelopes carrying `trace_id` for end-to-end observability:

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
- `AUTH`: `{ "token": "<jwt>" }` (first frame within 5s of connect)
- `PING`: `{ "ts": 1733842800 }`
- `TYPING_START`: `{ "channel_id": "..." }`
- `CHANNEL_SUBSCRIBE`: `{ "channel_id": "...", "after_seq": 100 }`

### Server -> Client Operations
- `READY`: `{ "user_id": "...", "guild_ids": [...] }`
- `PONG`: `{ "ts": 1733842800 }`
- `MESSAGE_CREATE`: New persisted message with monotonic `seq`
- `REACTION_ADD` / `REACTION_REMOVE`: Emoji reaction delta
- `TYPING_START`: Ephemeral typing notification
- `PRESENCE_UPDATE`: `{ "user_id": "...", "status": "online" | "offline" }`
- `VOICE_STATE_UPDATE`: `{ "channel_id": "...", "participants": [...] }`
- `RESYNC_REQUIRED`: Redis Pub/Sub recovered after a disconnect; the client backfills the active text channel from its last contiguous sequence.

---

## 4. External API Resilience & Security

| Integration | Timeout | Retry / Circuit Breaker | Security / Verification | Mock / Sandbox Mode |
|-------------|---------|-------------------------|-------------------------|---------------------|
| **LiveKit** | 3s / 5s | 2x exp backoff + jitter; circuit breaker opens on 5 consecutive failures | JWT signed with API secret; webhook HMAC-SHA256 verification | `VOICE_PROVIDER=mock` |
| **S3 / R2** | 3s | 2x exp backoff on presign; text chat unaffected if degraded | Presigned PUT scoped to exact key, MIME, and `Content-Length` | `STORAGE_PROVIDER=mock` |
| **Telegram** | 5s | Async queue with exp backoff + jitter (max 5 attempts) | `X-Telegram-Bot-Api-Secret-Token` header verification | `TELEGRAM_PROVIDER=mock` |

---

## 5. Observability (OpenTelemetry)
- Every incoming HTTP request and WebSocket frame extracts or generates a W3C `traceparent` (`trace_id`).
- Structured JSON logs include `timestamp`, `level`, `service`, `trace_id`, `user_id` (nullable), and `latency_ms`.
- **RED Metrics** (Rate, Errors, Duration) per route + WS connection/fan-out gauges exported via OTLP.
