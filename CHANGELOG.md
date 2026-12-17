# Changelog

All notable user-visible changes to QazCord are recorded here from merged pull requests.

## 2026-12-17

- Voice rooms now allow microphone access in the browser (#129, [PR #129](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/129)).
- AWS deployment no longer blocks the application rollout on Grafana startup; the workflow waits for the configured rollout window and treats the observability rollout as non-blocking (#100, [PR #126](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/126), [PR #127](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/127)).
- LiveKit Cloud and Telegram alert configuration are wired through AWS deployment settings without committing credentials (#123, [PR #125](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/125)).
- Grafana LGTM provisioning now includes QazCord RED/USE dashboards, alert rules, OTLP metrics/logs, and database query-span instrumentation; observability evidence is documented separately (#117, [PR #118](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/118), [PR #121](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/121)).
- The LGTM image startup security context is compatible with `grafana/otel-lgtm:0.11.0` while retaining `allowPrivilegeEscalation: false` (#115, [PR #116](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/116)).

## 2026-12-16

- Added the durable issue-to-production orchestrator and Telegram phone-to-dev intake, with issue traceability and branch-based execution (#75/#76, [PR #90](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/90), [PR #91](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/91)).
- Added OpenTelemetry trace context, RED/USE templates, and the LGTM deployment manifests (#77, [PR #93](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/93), [PR #114](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/114)).
- Added progressive k6/browser load-test scaffolding and documented which runs are not available locally (#78, [PR #94](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/94)).
- Added ingress/TLS manifests, security headers, and configurable domain routing for the deployment target (#79, [PR #92](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/92)).
- Added project delivery documents, skills inventory, and factual presentation notes (#80, [PR #95](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/95)).
- Hardened CORS, production secrets handling, S3 CORS, authentication races, WebSocket authorization, and upload limits (#73, [PR #81](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/81)).

## 2026-12-15

- Added server roles and account settings, replaced native dialogs with application modals, and stopped repeated guild-list requests (#85/#83, [PR #89](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/89), [PR #86](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/86), [PR #84](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/84)).
- Added hardened Docker/Kustomize/Terraform deployment foundations, Playwright E2E coverage, and Bandit SAST gates (#65/#63, [PR #66](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/66), [PR #64](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/64)).
- Added explicit application user IDs and VPC routing resources for the AWS target (#71, [PR #72](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pull/72)).

## Earlier releases

- The initial QazCord releases established the FastAPI/Postgres/Redis backend, Next.js client, guild/channel/message APIs, WebSocket broadcast, LiveKit voice, S3 attachments, authentication, migrations, and OpenAPI checks ([merged PRs #2, #4, #6, #8, #10, #12, #14, #16, #18, #20, #22, #24, #26, #29, #31, #32, #39, #41, #43, #45, #47, #51, #53, #55, #57, #58, #60, #62](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/pulls?q=is%3Apr+is%3Amerged)).
