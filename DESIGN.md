# DESIGN.md — QazCord Web Client Design Decisions

Living record of UI/UX decisions for `frontend/`. Source of intent: [`docs/product/design-review.md`](docs/product/design-review.md) ("Zero-Bloat Speed").
Scope of the `design/ui-polish` change: **presentation only**. No change to `/api/v1/...` calls, the `/ws` protocol, or the `livekit-client` connection logic.

## 1. Principles
1. **Fast and light first.** No new libraries, no `backdrop-blur`, no heavy animation. Only Tailwind utility classes and one 150 ms `transform` transition for the mobile drawer (disabled under `prefers-reduced-motion`).
2. **Hierarchy by surface depth, not decoration.** Three columns read as three layers: darkest rail → mid sidebar → chat stage.
3. **State is always visible.** Connection and voice state are shown with text + icon + colour (never colour alone).
4. **Readable by default.** Secondary text meets WCAG AA contrast on the dark surfaces.

## 2. Palette (Tailwind tokens)
| Role | Token | Notes |
|------|-------|-------|
| App background / guild rail | `zinc-950` (`#09090b`) | Darkest layer |
| Channel sidebar | `zinc-900` | Solid (was `zinc-900/70`) so it reads as its own layer |
| Chat stage | `zinc-950` | Content surface |
| Borders | `zinc-800` | Solid (was `/80`) |
| Primary text | `zinc-100` / `zinc-200` | Names / message body |
| Secondary text | `zinc-400` | Timestamps, section labels (was `zinc-500`, ~4.1:1 → now ~7.5:1) |
| Accent / selection | `indigo-600` | Active guild, send button, focus |
| Success / voice | `emerald-300…950` | Connected, voice joined |
| Warning | `amber-300…950` | Offline |
| Danger | `red-300…950` | Muted mic, errors |

Avatars use a fixed 6-colour set (`indigo/emerald/rose/amber/sky/fuchsia-600–700`) chosen by a hash of the author id, so a person keeps the same colour.

## 3. Typography
- System font stack from Tailwind defaults (no web-font download → better LCP).
- Message body `text-sm leading-6` (14/24) with `whitespace-pre-wrap` so line breaks are preserved.
- Author name `text-sm font-semibold`; timestamp `text-[11px] text-zinc-400`.
- Section labels (`TEXT CHANNELS`, `VOICE CHANNELS`) `text-[11px] uppercase tracking-wider font-semibold`.

## 4. Spacing & Sizing
- Rail 64 px, sidebar 240 px (unchanged from the design review); header height 48 px.
- Chat content is capped at `max-w-3xl` (~768 px) and centred, keeping line length readable on wide screens.
- Touch targets for icon buttons: `p-1.5` around a 16 px icon (≈ 28 px) on desktop; primary actions (menu, send) are ≥ 36 px.
- Uses `h-dvh` instead of `h-screen` so the mobile browser URL bar does not cut the composer off.

## 5. Components
- **Guild rail:** active guild is a rounded-xl tile with a white left indicator; inactive ones are rounded-2xl. Divider before Create / Join.
- **Channel list:** split into **Text Channels** and **Voice Channels** sections with headings. Active text channel has `aria-current="page"`.
- **Voice channel row:** speaker icon; turns emerald when this channel is the joined one.
- **Voice panel (sidebar footer):** card with "Voice Connected", channel name, mute toggle (`aria-pressed`), disconnect (phone-off icon) and a thin input-level bar. Replaces the cramped single line with a truncated room id.
- **Account row:** avatar initials, username, mic settings, logout.
- **Connection pill (header, always visible):** `Connected` (emerald) / `Offline` (amber), `role="status"`. Placed in the header so it stays visible on mobile where the sidebar is hidden.
- **Message feed:** avatar + name + time on the first message of a run; follow-up messages from the same author within 5 min are collapsed (time shown on hover). Day separators. Own messages show the display name instead of a raw id prefix. Empty state text. Container is `role="log"` / `aria-live="polite"`.
- **Composer:** `max-w-3xl`, visible focus ring, `aria-label`s.
- **Auth form:** `aria-label`s, `autoComplete` hints, `role="alert"` for errors.

## 6. Responsive behaviour
| Breakpoint | Behaviour |
|------------|-----------|
| `< md` (768 px) | Rail + sidebar become an off-canvas drawer (`fixed`, `translate-x`), opened by the hamburger in the header and closed by the ✕ button, the backdrop or by choosing a text channel. When in voice, a compact pill in the header gives mute / disconnect without opening the drawer. |
| `≥ md` | Static three-column layout, no drawer. |

## 7. Accessibility
- Every icon-only button has an `aria-label` (and `title`).
- `focus-visible` outline (indigo) on interactive elements.
- Toggle state exposed with `aria-pressed` / `aria-expanded` / `aria-current`.
- `prefers-reduced-motion` honoured in `globals.css`.

## 8. Performance notes
- No new dependencies. Icons added from the already-installed `lucide-react` (`Menu`, `X`, `PhoneOff`, `Volume2`); `Headphones` import removed.
- No blur, no gradients, no animated backgrounds.
- Message grouping and date formatting are O(n) per render over the loaded page (50 messages); list virtualisation from the design review remains a follow-up.
- Production build (`npm run build`) passes; route `/` first-load JS is 266 kB (dominated by `livekit-client`, unchanged by this work).

## 9. Change log
| Change | Why |
|--------|-----|
| Solid surface colours per column | Clear 3-layer hierarchy |
| Text / Voice sections in the sidebar | Voice channels were mixed with text and only distinguishable by icon colour |
| Voice panel card + mic-off / phone-off icons | Previous "Voice: <room id>…" line was unreadable and "Leave" was an unlabeled word |
| Header connection pill | Status was only a tiny icon in the sidebar footer, hidden on mobile |
| Grouped messages, avatars, times, day dividers, `max-w-3xl` | Chat was a flat list showing `author_id` slice and `#seq` |
| Drawer navigation `< md` | Fixed 304 px of columns left no room for chat on phones |
| `zinc-500` → `zinc-400` for secondary text | Contrast |
| `h-screen` → `h-dvh` | Mobile browser chrome overlap |

## 10. Not done / follow-ups
- **Reconnecting / Backfilling states** of the connection pill need WebSocket reconnect logic; out of scope because the `/ws` protocol must not change. Today the pill shows `Connected` / `Offline`.
- Unread badges, `Ctrl/Cmd+K` quick switcher, message virtualisation, optimistic pending messages (from `design-review.md`).
- Author display names for other users: the API returns only `author_id`; a lookup endpoint/field is needed.

## 11. Design contribution workflow
- Start every design or UI change from a GitHub Issue with a relevant repository label. Keep the Issue specific about the user-facing outcome and acceptance criteria.
- Create a separate branch from the current `main` for the change. Do not commit or push directly to `main`.
- Open a pull request that references the Issue with `Closes #<number>` or `Refs #<number>`. Describe the changed screens and states, and include screenshots or other evidence when they help reviewers assess the UI.
- State explicitly whether the change is presentation-only. If it changes API calls, the WebSocket protocol, LiveKit behavior, or other runtime behavior, call that out in the PR and make sure the Issue covers that scope.
- List the checks actually run and their outcomes. Do not report a check as passing when it was not run.
