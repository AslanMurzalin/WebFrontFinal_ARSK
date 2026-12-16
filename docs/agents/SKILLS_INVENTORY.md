# Skills Inventory

This repository uses open-source `SKILL.md` packages vendored from [garrytan/gstack](https://github.com/garrytan/gstack) (pinned ref: `main`) alongside portable shims in `.agents/skills/bin/` and `.agents/skills/design/dist/design` so all skill references resolve on a clean machine.

## Clean-Machine Installation & Verification

Run from the repository root (links `$HOME/.claude/skills/gstack` to `.agents/skills/`):

```bash
bash .agents/skills/setup-gstack.sh
```

To verify all 11 skills and `gstack/bin/*` helpers with an empty `HOME`:

```bash
bash .agents/skills/test-clean-home.sh
```

Latest clean-`HOME` verification log: [clean-home-test.log](./clean-home-test.log) (`PASS` — all 11 skills + `gstack-paths`, `gstack-skill-load`, `gstack-skill-start`, `gstack-slug`, `design/dist/design`).

## Installed Open-Source Skills (`garrytan/gstack`)

| # | Skill | Path | Source URL | Purpose | Usage Evidence |
|---|-------|------|------------|---------|----------------|
| 1 | `office-hours` | [SKILL.md](../../.agents/skills/office-hours/SKILL.md) | https://github.com/garrytan/gstack/tree/main/office-hours | YC-style product interrogation: demand reality, framing, and design doc before coding | Executed ([office-hours.md](../product/office-hours.md)) |
| 2 | `autoplan` | [SKILL.md](../../.agents/skills/autoplan/SKILL.md) | https://github.com/garrytan/gstack/tree/main/autoplan | Automated CEO, design, and engineering review pipeline | Orchestrated sequential reviews |
| 3 | `plan-ceo-review` | [SKILL.md](../../.agents/skills/plan-ceo-review/SKILL.md) | https://github.com/garrytan/gstack/tree/main/plan-ceo-review | CEO/product strategy review, scope cuts, and 10-star ambition check | Executed ([ceo-review.md](../product/ceo-review.md)) |
| 4 | `plan-design-review` | [SKILL.md](../../.agents/skills/plan-design-review/SKILL.md) | https://github.com/garrytan/gstack/tree/main/plan-design-review | Interactive UI/UX and design-system review before implementation | Executed ([design-review.md](../product/design-review.md)) |
| 5 | `plan-eng-review` | [SKILL.md](../../.agents/skills/plan-eng-review/SKILL.md) | https://github.com/garrytan/gstack/tree/main/plan-eng-review | Architecture, data flow, failure modes, and test-matrix engineering review | Executed ([eng-review.md](../product/eng-review.md)) |
| 6 | `review` | [SKILL.md](../../.agents/skills/review/SKILL.md) | https://github.com/garrytan/gstack/tree/main/review | Pre-PR diff review for production bugs, security issues, and regressions | Pending |
| 7 | `qa` | [SKILL.md](../../.agents/skills/qa/SKILL.md) | https://github.com/garrytan/gstack/tree/main/qa | Browser-based QA verification and bug-to-regression testing | Pending (API/build QA run on Issue #1; browser E2E pending) |
| 8 | `ship` | [SKILL.md](../../.agents/skills/ship/SKILL.md) | https://github.com/garrytan/gstack/tree/main/ship | Pre-merge verification, test/review gates, and evidence-rich PR creation | Pending |
| 9 | `careful` | [SKILL.md](../../.agents/skills/careful/SKILL.md) | https://github.com/garrytan/gstack/tree/main/careful | Guardrail against destructive shell/infra commands | Active ([check-careful.sh](../../.agents/skills/careful/bin/check-careful.sh)) |
| 10 | `freeze` | [SKILL.md](../../.agents/skills/freeze/SKILL.md) | https://github.com/garrytan/gstack/tree/main/freeze | Lock edits to a scoped directory during focused debugging/refactors | Available ([check-freeze.sh](../../.agents/skills/freeze/bin/check-freeze.sh)) |
| 11 | `unfreeze` | [SKILL.md](../../.agents/skills/unfreeze/SKILL.md) | https://github.com/garrytan/gstack/tree/main/unfreeze | Clear directory edit locks set by `freeze` | Available |

## Custom Project Skills (`.agents/skills/`)

Per `AGENTS.md` Section 5, we authored 3 custom `SKILL.md` packages tailored to QazCord's domain, each with trigger rules, a step-by-step workflow, a checklist, and a runnable helper script in `bin/`:

| # | Skill | Path | Purpose | Helper Script & Run Evidence |
|---|-------|------|---------|------------------------------|
| 1 | `domain-invariants-reviewer` | [SKILL.md](../../.agents/skills/domain-invariants-reviewer/SKILL.md) | Reviews diffs against QazCord invariants (monotonic `seq`, `client_nonce` idempotency, atomic invites, refresh rotation, guild RBAC, WS membership) | [check-guild-rbac.py](../../.agents/skills/domain-invariants-reviewer/bin/check-guild-rbac.py) · [Run log](./skill-runs/domain-invariants-reviewer.log) |
| 2 | `openapi-drift-auditor` | [SKILL.md](../../.agents/skills/openapi-drift-auditor/SKILL.md) | Compares FastAPI schema, `docs/specs/openapi.yaml`, and `frontend/src/api/openapi.d.ts` and prints exact regeneration commands | [audit-openapi-drift.mjs](../../.agents/skills/openapi-drift-auditor/bin/audit-openapi-drift.mjs) · [Run log](./skill-runs/openapi-drift-auditor.log) |
| 3 | `load-test-bottleneck-analyzer` | [SKILL.md](../../.agents/skills/load-test-bottleneck-analyzer/SKILL.md) | Parses k6 JSON summaries + DB/OTel metrics (or static repo readiness) into ranked N+1, index, pool, and cache bottlenecks | [analyze-k6-bottlenecks.py](../../.agents/skills/load-test-bottleneck-analyzer/bin/analyze-k6-bottlenecks.py) · [Run log](./skill-runs/load-test-bottleneck-analyzer.log) |
