# Design Review — UX, Layout & Performance Budget

**Date:** 2026-12-10  
**Skill:** `gstack/plan-design-review`  
**Input:** [office-hours.md](./office-hours.md), [ceo-review.md](./ceo-review.md)

---

## 1. Design Philosophy: "Zero-Bloat Speed"

The UI must communicate **speed, clarity, and reliability** immediately:
- Dark-first high-contrast palette (clean slate/zinc surfaces, crisp typography, zero heavy blur/glassmorphism filters that hurt low-end GPUs).
- Instant optimistic feedback: sending a message renders locally in `<16ms` with a subtle pending state until server ACK.
- Always-visible **Connection Health Pill** (Connected / Reconnecting / Backfilling) so users trust the app on unstable networks.

---

## 2. Core Layout & Information Architecture

### Desktop (>= 1024px) — Classic 3-Column Shell
1. **Guild Rail (64px fixed):** Guild icons/initials, `+` Create/Join Guild button, user settings/Telegram link trigger at bottom.
2. **Channel & Voice Sidebar (240px fixed):**
   - Guild header + Invite button.
   - Text Channels (`# general`, `# dev`, etc.) with unread dot/mention badge.
   - Voice Channels (`🔊 Lounge`) showing live connected participants in real time.
   - **Sticky Voice Control Bar** at bottom (Mute, Deafen, Screen Share, Disconnect, Network Quality indicator).
3. **Main Stage (Fluid):**
   - Channel header (name, topic, search/member drawer toggle).
   - Virtualized Message Feed (grouped consecutive messages from same author, inline R2 image/file previews, emoji reactions, reply quote).
   - Composer (auto-expanding textarea, drag-and-drop R2 upload, character/rate-limit feedback).

### Mobile (< 768px) — Swipe / Drawer Navigation
- Collapsible left drawer for Guilds + Channels; full-width Main Stage for chat/voice so it feels like a native lightweight messenger.

---

## 3. UI/UX Standards & Cuts

| Item | Decision |
|------|----------|
| **Component System** | `shadcn/ui` + Tailwind CSS (accessible Radix primitives, keyboard-navigable). |
| **Message Virtualization** | Virtualized scroll list so 10,000+ message channels stay under 50MB DOM memory. |
| **Core Web Vitals Targets** | `LCP < 1.5s`, `INP < 100ms`, `CLS < 0.05`. |
| **Design Cuts** | No custom animated profile banners, no nitro gradients, no heavy Lottie animations, no WYSIWYG rich-text toolbar (clean Markdown + `@mention` autocomplete only). |
| **Accessibility** | Full keyboard shortcuts (`Ctrl/Cmd+K` quick channel switcher, `Esc` close modals), ARIA roles on live regions and voice controls. |
