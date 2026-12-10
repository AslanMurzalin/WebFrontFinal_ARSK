# Skills Inventory

This repository uses open-source `SKILL.md` packages from [garrytan/gstack](https://github.com/garrytan/gstack) alongside custom project-specific skills in `.agents/skills/`.

## Installed Open-Source Skills (`garrytan/gstack`)

| # | Skill | Path | Source URL | Purpose | Usage Evidence |
|---|-------|------|------------|---------|----------------|
| 1 | `office-hours` | [SKILL.md](../../.agents/skills/office-hours/SKILL.md) | https://github.com/garrytan/gstack/tree/main/office-hours | YC-style product interrogation: demand reality, framing, and design doc before coding | Executed ([office-hours.md](../product/office-hours.md)) |
| 2 | `autoplan` | [SKILL.md](../../.agents/skills/autoplan/SKILL.md) | https://github.com/garrytan/gstack/tree/main/autoplan | Automated CEO, design, and engineering review pipeline | Orchestrated sequential reviews |
| 3 | `plan-ceo-review` | [SKILL.md](../../.agents/skills/plan-ceo-review/SKILL.md) | https://github.com/garrytan/gstack/tree/main/plan-ceo-review | CEO/product strategy review, scope cuts, and 10-star ambition check | Executed ([ceo-review.md](../product/ceo-review.md)) |
| 4 | `plan-design-review` | [SKILL.md](../../.agents/skills/plan-design-review/SKILL.md) | https://github.com/garrytan/gstack/tree/main/plan-design-review | Interactive UI/UX and design-system review before implementation | Executed ([design-review.md](../product/design-review.md)) |
| 5 | `plan-eng-review` | [SKILL.md](../../.agents/skills/plan-eng-review/SKILL.md) | https://github.com/garrytan/gstack/tree/main/plan-eng-review | Architecture, data flow, failure modes, and test-matrix engineering review | Executed ([eng-review.md](../product/eng-review.md)) |
| 6 | `review` | [SKILL.md](../../.agents/skills/review/SKILL.md) | https://github.com/garrytan/gstack/tree/main/review | Pre-PR diff review for production bugs, security issues, and regressions | Pending |
| 7 | `qa` | [SKILL.md](../../.agents/skills/qa/SKILL.md) | https://github.com/garrytan/gstack/tree/main/qa | Browser-based QA verification and bug-to-regression testing | Pending |
| 8 | `ship` | [SKILL.md](../../.agents/skills/ship/SKILL.md) | https://github.com/garrytan/gstack/tree/main/ship | Pre-merge verification, test/review gates, and evidence-rich PR creation | Pending |
| 9 | `careful` | [SKILL.md](../../.agents/skills/careful/SKILL.md) | https://github.com/garrytan/gstack/tree/main/careful | Guardrail against destructive shell/infra commands | Active |
| 10 | `freeze` | [SKILL.md](../../.agents/skills/freeze/SKILL.md) | https://github.com/garrytan/gstack/tree/main/freeze | Lock edits to a scoped directory during focused debugging/refactors | Available |
| 11 | `unfreeze` | [SKILL.md](../../.agents/skills/unfreeze/SKILL.md) | https://github.com/garrytan/gstack/tree/main/unfreeze | Clear directory edit locks set by `freeze` | Available |

## Custom Project Skills (`.agents/skills/`)

Per `AGENTS.md` Section 5, we will author 2–3 custom `SKILL.md` packages tailored to our Discord-clone domain (e.g., WebSocket/LiveKit contract verification, OpenAPI-to-client sync, and Phone-to-Dev / Red-Team QA workflows).

| # | Skill | Path | Purpose | Status |
|---|-------|------|---------|--------|
| 1 | *TBD* | — | — | Planned |
| 2 | *TBD* | — | — | Planned |
