# Open Issue Plan

Refreshed 2026-12-16 from GitHub issues, pull requests, and the visible repository branches.

## Priority order

Issues #73 and #75 are closed, and #76 is closed by PR #91. Continue with the remaining issues in the requested order: Telegram, .kz ingress/TLS, OpenTelemetry, load-test, then docs.

| Order | Issue | Priority group | Existing work at plan time | Next action |
|---:|---:|---|---|---|
| 1 | [#73](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/73) | Security | Closed by PR [#81](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/81). | Complete. |
| 2 | [#75](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/75) | Feature / AI agent | Closed by PR [#90](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/90). | Complete; live external runner side effects remain partial. |
| 3 | [#76](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/76) | Feature / phone-triggered | Closed by PR [#91](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/91). | Complete as mocked/partial contract; live Telegram/STT remains needs human. |
| 4 | [#79](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/79) | Infrastructure / security | No matching open PR or branch found. | Add ingress and cert-manager configuration; leave domain and SSL Labs proof `needs human`. |
| 5 | [#77](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/77) | Infrastructure / observability | No matching open PR or branch found. | Add OTel instrumentation, structured logs, dashboard/alert config, and tests. |
| 6 | [#78](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/78) | Load test | No matching open PR or branch found. | Add configurable browser/protocol suite; mark tier runs and OTel screenshots `not run`. |
| 7 | [#80](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/80) | Docs | No matching open PR or branch found. | Complete factual runbooks and templates; leave human evidence `needs human`. |

## Closed during this effort

- [#74](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/74) was merged by PR [#82](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/82) and is now closed.

## Per-issue branch / PR audit

Before starting each item, re-run the open-PR query and inspect remote branches. If another contributor has begun the same issue, do not duplicate their work; record the contributor, branch/PR, and disposition here. Local `gh auth status` was invalid on 2026-12-16, so GitHub connector reads and the signed-in browser were used for the remote audit.
