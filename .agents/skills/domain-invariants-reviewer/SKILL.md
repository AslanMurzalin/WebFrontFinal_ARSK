---
name: domain-invariants-reviewer
description: >
  Review diffs and backend code against QazCord's core domain invariants:
  monotonic per-channel seq, client_nonce idempotency, atomic invite consumption,
  refresh-token rotation, RBAC (OWNER/MODERATOR/MEMBER) on every guild-scoped route,
  and WebSocket membership checks. Trigger whenever reviewing a PR/diff touching
  src/webfront/, adding or modifying API/WS routes, or auditing auth/guild/message logic.
---

# QazCord Domain Invariants Reviewer

Review backend changes in `src/webfront/` against QazCord's six non-negotiable domain invariants.

## Step-by-Step Workflow

1. **Run the RBAC helper script** on changed files (or all backend routes if reviewing the full repo):
   ```bash
   uv run python .agents/skills/domain-invariants-reviewer/bin/check-guild-rbac.py --all
   ```
   For a branch diff against `main`:
   ```bash
   uv run python .agents/skills/domain-invariants-reviewer/bin/check-guild-rbac.py --diff main
   ```
2. **Inspect the diff** (`git diff main...HEAD -- src/webfront/`) and verify each touched invariant below.
3. **Check `src/webfront/messages.py` & `src/webfront/models.py`**:
   - Confirm per-channel `seq` is allocated atomically inside the DB transaction (locking the `Channel` row with `with_for_update()` or atomic increment) so concurrent sends never collide or reorder.
   - Confirm `client_nonce` idempotency is enforced via `(channel_id, client_nonce)` unique constraint and duplicate sends return the existing message instead of `500` or duplicate rows.
4. **Check `src/webfront/guilds.py`**:
   - Confirm invite join (`POST /invites/{code}/join`) consumes `uses_count` atomically (`UPDATE ... WHERE uses_count < max_uses` or `SELECT ... FOR UPDATE`) and checks `expires_at`.
   - Confirm every `{guild_id}` and `{channel_id}` endpoint calls `require_guild_member(...)` with appropriate `allowed_roles` (`OWNER`, `MODERATOR`, `MEMBER`).
5. **Check `src/webfront/auth.py`**:
   - Confirm `/refresh` validates the hashed refresh token, revokes/rotates it on use, and rejects reuse of already-revoked tokens.
6. **Check `src/webfront/ws.py`**:
   - Confirm `websocket_gateway` verifies JWT on `AUTH`, checks guild/channel membership before subscribing or broadcasting `TYPING_START` / channel events, and does not leak events to non-members.
7. **Report findings** grouped by severity (`CRITICAL`, `HIGH`, `MEDIUM`) with exact `file:line` references and missing regression tests.

## Checklist

- [ ] `check-guild-rbac.py` exits `0` with zero unprotected `{guild_id}` / `{channel_id}` routes.
- [ ] Monotonic per-channel `seq` allocation is race-free under concurrent `POST /channels/{channel_id}/messages`.
- [ ] `client_nonce` idempotency prevents duplicate messages on retries.
- [ ] Invite consumption is atomic and respects `max_uses` and `expires_at`.
- [ ] Refresh-token rotation revokes old tokens and blocks token replay.
- [ ] WebSocket `AUTH`, `TYPING_START`, and channel broadcasts enforce guild membership.
