# Open Issue Plan

Refreshed 2026-12-16 from GitHub issues, pull requests, and the visible repository branches.

## Priority order

The security issue already has a submitted PR. Issue #75 is the active implementation in this checkout and will be completed first; after it, continue with the remaining issues in the priority order below.

| Order | Issue | Priority group | Existing work at plan time | Next action |
|---:|---:|---|---|---|
| 1 | [#73](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/73) | Security | PR [#81](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/81), branch `security/backend-hardening`; open, no checks/reviews reported by the GitHub connector. | Independent regression/security QA, then merge when checks and review are clear. |
| 2 | [#75](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/75) | Feature / AI agent | Active local branch `codex/issue-75-orchestrator`; no matching remote branch or PR found. | Finish implementation, migration, full QA, and evidence PR. |
| 3 | [#76](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/76) | Feature / phone-triggered | No matching open PR or branch found. | Implement mocked Telegram/STT contracts and secure webhook handling. |
| 4 | [#77](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/77) | Infrastructure / observability | No matching open PR or branch found. | Add OTel instrumentation, structured logs, dashboard/alert config, and tests. |
| 5 | [#79](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/79) | Infrastructure / security | No matching open PR or branch found. | Add ingress and cert-manager configuration; leave domain and SSL Labs proof `needs human` until actually provisioned and measured. |
| 6 | [#78](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/78) | Load test | No matching open PR or branch found. | Add configurable browser/protocol suite; mark tier runs and OTel screenshots `not run` until executed against a provisioned environment. |
| 7 | [#80](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/80) | Docs | No matching open PR or branch found. | Complete factual runbooks and templates; leave interviews, costs, drills, and presentation evidence `needs human` where no verified source exists. |

## Closed during this effort

- [#74](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/74) was merged by PR [#82](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/82) and is now closed.

## Per-issue branch / PR audit

Before starting each item, re-run the open-PR query and inspect remote branches. If another contributor has begun the same issue, do not duplicate their work; record the contributor, branch/PR, and disposition here. Local `gh auth status` was invalid on 2026-12-16, so GitHub connector reads and the signed-in browser were used for the remote audit.
