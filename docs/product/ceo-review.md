# CEO Review — Strategy, Scope & Cuts

**Date:** 2026-12-10  
**Skill:** `gstack/plan-ceo-review`  
**Mode:** Hold Scope + Selective Differentiation (Track B — Team Chat & Voice Hub)  
**Input:** [office-hours.md](./office-hours.md)  
**Benchmark & Track B Conflict:** [competitors-and-track.md](./competitors-and-track.md)

---

## 1. Strategic Verdict

The "lightweight & always-available Discord alternative" positioning works **only** if we ship a razor-sharp vertical slice that feels noticeably faster and more reliable than Discord on day 1, rather than a feature-bloated half-working clone.

### 10-Star Differentiators (Kept)
1. **Instant Cold Load & Low Memory:** Fast Next.js App Router shell with virtualized message list and minimal client state.
2. **Resilient Real-Time Sync:** WebSocket gateway with sequence numbers, exponential-backoff reconnect, and gapless message backfill—never silently drops messages on flaky Wi-Fi/4G.
3. **1-Click Adaptive Voice (LiveKit):** Join a voice channel in <500ms with automatic audio-only / low-bitrate fallback.
4. **Telegram Continuity Loop:** Offline `@mentions` and channel digests delivered via Telegram Bot API with deep-link back into the exact channel/message (built-in growth & retention loop).

---

## 2. Explicit Scope Cuts (What Was Cut & Why)

| Feature | Decision | Rationale |
|---------|----------|-----------|
| Direct Messages (1:1 DMs) & Group DMs | **CUT from V1** | Guilds + Channels already cover squad communication; DMs double the presence/unread state machine complexity. |
| Threaded Replies & Forum Channels | **CUT from V1** | Flat channel history + reply-to-message quote is sufficient for V1 and keeps schema/UI lean. |
| Custom Emoji / Sticker Packs / Nitro Themes | **CUT from V1** | Zero core value; adds asset bloat that contradicts "lightweight". Standard Unicode emoji reactions only. |
| Granular 40-Flag Role Permission Matrix | **CUT from V1** | Replaced with 3-tier Guild RBAC (`OWNER`, `MODERATOR`, `MEMBER`) + channel read/write lock. |
| Bot Marketplace / OAuth2 Apps | **CUT from V1** | Replaced by our first-party Telegram Bot integration. |
| Full Video Grid (>4 streams) | **CUT from V1** | V1 supports voice + 1 active screen share per room to protect bandwidth and server cost. |

---

## 3. Built-In Growth Loop & Funnel

- **Growth Loop:** User creates Guild -> copies 1-click Invite Link (`/invite/<code>`) -> shares in Telegram/WhatsApp -> teammates join in <15s (zero heavy app download) -> offline mentions ping via Telegram -> drives Day-7 retention.
- **Instrumented Funnel (`AGENTS.md`):** `UTM -> Landing -> Signup/Guest-Upgrade -> Join/Create Guild -> First Message or Voice Join ("Aha!") -> Day-7 Retention`.

---

## 4. Risks & Mitigations

- **Risk:** Load testing (1K -> 100K VUs) overwhelms single WebSocket/DB instance.  
  **Mitigation:** Redis Pub/Sub horizontal WS fan-out, PgBouncer connection pooling, and sandboxed/mocked LiveKit/Telegram adapters during high-scale load runs.
- **Risk:** Scope creep before Dec 17 deadline.  
  **Mitigation:** Strict V1 freeze on the cut list above; every PR must map to a labeled GitHub Issue.
