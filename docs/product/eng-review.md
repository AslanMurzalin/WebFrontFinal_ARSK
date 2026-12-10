# Engineering Review — Architecture, Resilience & Verification

**Date:** 2026-12-10  
**Skill:** `gstack/plan-eng-review`  
**Inputs:** [office-hours.md](./office-hours.md), [ceo-review.md](./ceo-review.md), [design-review.md](./design-review.md)

---

## 1. System Architecture

```
[Next.js App Router (TS + Zustand + LiveKit Client)]
        |  HTTPS (REST)          |  WSS (Gateway Events)        |  WebRTC (Media)
        v                        v                              v
[NGINX / Ingress (TLS 1.3, Rate Limits, Headers)]         [LiveKit SFU]
        |                        |                              | (Webhooks)
        v                        v                              v
[FastAPI Backend (REST + WS Gateway + OTel)] <------------------+
        |                        |
        +---> [Redis: Pub/Sub Fan-out, Presence TTLs, Nonce Dedup, Async Queue]
        +---> [PgBouncer -> PostgreSQL (Forward-Only Migrations)]
        +---> [S3 / Cloudflare R2 (Presigned Media Uploads)]
        +---> [Telegram Bot API (Async Worker: Mentions + Phone-to-Dev)]
```

### Stack Decisions
- **Frontend:** Next.js (App Router, TypeScript), Tailwind CSS, `shadcn/ui`, Zustand, `@livekit/components-react` (or `livekit-client`), generated typed API client from `docs/specs/openapi.yaml`.
- **Backend:** Python 3.14+ (`pyproject.toml`), FastAPI, Pydantic v2, SQLAlchemy 2.0 (async) + Alembic, `redis.asyncio`, `opentelemetry-sdk`.
- **Contract-First:** `docs/specs/openapi.yaml` (OpenAPI 3.1) is the single source of truth. CI fails if FastAPI schema or frontend generated TypeScript types drift.

---

## 2. Core Domain Complexity & Failure Modes

| Subsystem | Complexity / Invariant | Failure Mode & Mitigation |
|-----------|------------------------|---------------------------|
| **WebSocket Gateway** | Per-channel monotonic `seq` + Redis Pub/Sub horizontal fan-out across pods | Dropped WS / pod restart -> client reconnects with `last_seq` and fetches gapless backfill; heartbeat timeout (30s) cleans up stale presence. |
| **Idempotent Messaging** | `client_nonce` (UUIDv7) per message send | Network retry duplicates message -> Redis/DB unique `(channel_id, author_id, client_nonce)` returns existing message cleanly. |
| **Voice Room State (LiveKit)** | Ephemeral room participants synced via LiveKit server webhooks + WS broadcast | Missed webhook -> periodic reconciliation TTL + LiveKit webhook HMAC signature verification + idempotent event handling. |
| **Media Uploads (R2/S3)** | Direct-to-bucket presigned PUT URLs (max 10MB, allowlisted MIME types) | Backend never buffers file bytes; orphaned uploads cleaned via R2 lifecycle rule if not attached to a message within 15 min. |
| **Guild RBAC & Invites** | Atomic invite redemption (`max_uses`, `expires_at` with `UPDATE ... RETURNING` / row lock) | Race condition on last invite use -> prevented by atomic SQL conditional update. |

---

## 3. External API Resilience (>= 3 Non-Trivial APIs)

1. **LiveKit (WebRTC SFU):**
   - Timeouts: 3s connect / 5s read on token & room admin calls.
   - Retries: 2x exponential backoff + jitter on idempotent room queries; circuit breaker falls back to "voice temporarily unavailable" without breaking text chat.
   - CI/Load Mode: Deterministic `MockVoiceProvider` behind `VOICE_PROVIDER=mock` env switch.
2. **S3 / Cloudflare R2:**
   - Timeouts: 3s presign / head-object check.
   - Graceful degradation: Text messaging remains 100% operational if object storage is degraded.
3. **Telegram Bot API:**
   - Async queue worker (never block HTTP/WS request path on Telegram).
   - Exponential backoff + jitter on `429`/`5xx`; webhook secret header verification for Phone-to-Dev commands.

---

## 4. Security, Observability & Testing Matrix

- **Auth:** JWT access tokens (15m) + HttpOnly rotating refresh tokens (Redis-backed revocation) + Argon2id password hashing.
- **Security Gates:** `gitleaks`, `Semgrep`/`Bandit`, strict CORS, per-IP & per-user rate limits, RBAC checks on every channel/guild/voice endpoint (IDOR-tested by Red-Team QA).
- **Observability:** End-to-end `trace_id` propagated via HTTP `traceparent` and WS event envelopes; structured JSON logs with `trace_id` & `user_id` (zero PII/secrets).
- **Test Matrix:**
  - **Unit:** Domain state machines, RBAC, nonce dedup, invite atomicity.
  - **Integration:** FastAPI + real Postgres + Redis (via Docker/testcontainers) + mocked LiveKit/R2/Telegram.
  - **Contract:** OpenAPI 3.1 schema drift check + webhook signature tests.
  - **E2E (Playwright):** Signup -> Create Guild -> Send Message -> Reconnect Backfill -> Join Voice Room (mocked media).
  - **Load Suite (7 Tiers: 1K -> 100K VUs):** `k6` + `k6/browser` combining real browser LCP/INP/message-send flows with protocol-level WS/REST VUs (strictly no `/health`-only benchmarking).
