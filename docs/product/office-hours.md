# Office Hours — Product & Demand Framing

**Date:** 2026-12-10  
**Branch:** `docs/setup-agents`  
**Mode:** Startup Mode (Pre-Product)  
**Skill:** `gstack/office-hours`

---

## 1. Problem Statement & Positioning

> *"It should be lightweight and available."*

Discord's desktop and web clients regularly consume 500MB–1.2GB+ of RAM, struggle on low-spec laptops and congested mobile networks, and face regional availability/throttling friction in CIS/KZ. Existing alternatives either lack real-time voice rooms (Slack, Telegram groups) or are equally heavy Electron apps (Guilded, Element).

**Core Thesis:** Build a **lightweight, always-available community & voice hub**—a fast Next.js web client (<50MB JS/runtime footprint, instant cold load) backed by a resilient FastAPI + Redis Pub/Sub WebSocket gateway and LiveKit WebRTC voice rooms, with a Telegram Bot bridge for notifications and mobile-first workflows.

---

## 2. The 6 YC Forcing Questions

1. **Demand Reality:** Who needs this *this week*? Student study groups, local gaming squads, and dev teams on mid/low-spec hardware or unstable connections who currently bounce between Telegram (for reliability) and Discord (for voice/channels).
2. **Status Quo:** Users currently keep Telegram open for text + reliability and reluctantly launch heavy Discord desktop/browser tabs only when voice is needed—causing fragmented chat history and missed pings.
3. **Desperate Specificity:** Our first ICP is **KZ/CIS university tech/gaming communities (10–100 members per server)** who want organized channels + 1-click low-latency voice without a 1GB RAM tax or VPN/availability headaches.
4. **Narrowest Wedge (V1 Walking Skeleton):**
   - **Guilds (Servers) + Text Channels** with real-time WebSocket messaging, typing indicators, presence, and S3/R2 file attachments.
   - **1-Click Voice Rooms** powered by LiveKit (adaptive bitrate for poor networks, join/leave state synced via WebSockets).
   - **Telegram Notification Bridge** (offline mentions/alerts routed to Telegram).
5. **Observation & Surprise:** Most "Discord clones" fail because they spend 80% of time on cosmetic settings (custom stickers, Nitro themes, complex permission matrices) instead of **connection resilience** (reconnect/backfill on dropped sockets) and **low-latency voice**.
6. **Future-Fit:** A lean web-first + WebRTC + Telegram-connected architecture stays fast on any browser, scales horizontally via Redis Pub/Sub + LiveKit SFU, and avoids Electron bloat.

---

## 3. Premise Challenge

| Premise | Challenge | Decision |
|---------|-----------|----------|
| "Build a full Discord clone" | Full Discord parity (threads, forums, bots SDK, DMs, Nitro, custom emojis, 40+ permissions) guarantees unfinished scope before Dec 17. | **Cut to V1 Wedge:** Guilds, Text Channels, 1-Click LiveKit Voice Rooms, R2 Attachments, Telegram Bridge. |
| "Users will switch for UI alone" | UI clones don't overcome switching costs. Availability, speed (<1.5s LCP), and Telegram notification continuity are the real wedge. | **Enforce Performance Budget:** Target <200KB initial gzipped JS, <150ms p95 message fan-out, and graceful WS reconnect + message backfill. |
| "Static demo / CRUD is enough" | `AGENTS.md` forbids toy CRUD. Real domain complexity is required. | **Real Complexity:** Stateful WebSocket gateway with sequence-numbered event replay, optimistic UI + idempotency keys, LiveKit token/room state machine, and RBAC. |

---

## 4. Approaches Considered

1. **Option A — Minimalist Text + LiveKit Voice Guilds + Telegram Bridge (CHOSEN):**
   - Tightly scoped V1 vertical slice with real-time WS + WebRTC + R2 + Telegram.
   - Fits 7-day Walking Skeleton and 1K–100K load-test requirements.
2. **Option B — Full Discord Parity (DMs, Forums, Threads, Bot Marketplace):**
   - **Rejected:** Too broad for V1; dilutes engineering quality and load-test depth.
3. **Option C — Text-Only Slack/Chat Clone:**
   - **Rejected:** Drops LiveKit WebRTC, losing the primary reason users tolerate Discord's bloat.

---

## 5. Validation Plan & Kill/Pivot Criteria (Per `AGENTS.md`)

- **CusDev:** Conduct >= 15 *Mom Test* interviews with KZ/CIS student/dev/gaming community leads (`docs/product/cusdev-script.md`, `cusdev-log.md`, `cusdev-synthesis.md`).
- **WTP / Demand Proof (3 of 6):**
  1. Anti-Wrapper test (real-time multi-user state + WebRTC SFU cannot be replicated in ChatGPT).
  2. Smoke-test landing page with real pricing tiers & waitlist/pilot CTA.
  3. Concierge/pilot onboarding for 5 real community teams.
- **Kill / Pivot Criteria:** If < 3 of 15 ICPs agree to test the V1 link with their squad, or if Day-7 retention across the first 5 pilot teams is < 20%, pivot the wedge (e.g., to async-first dev/study voice huddles).
