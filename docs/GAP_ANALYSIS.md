# QazCord final-project requirements gap analysis

**Audit issue:** [#144](https://github.com/AslanMurzalin/WebFrontFinal_ARSK/issues/144)  
**Audit date:** 17 December 2026  
**Scope:** repository deliverables and Parts 1–3 of `final-project-requirements.md`.  
**Reference:** read-only clone of [saym05/ai-native-production-engineering](https://github.com/saym05/ai-native-production-engineering) at `C:\tmp\ref`.

Statuses are based on files and explicit status markers in the repository, not on claims that require a live environment. `DONE` means the artifact and local/CI evidence are present; `PARTIAL` means a template, mock, or unverified deployment exists; `MISSING` means the required artifact or implementation was not found. The reference column only records structural material that could inform a later QazCord-specific implementation; it is not evidence for QazCord.

| Requirement | Our status | In reference repo? | Plan |
|---|---|---|---|
| Public repository, `.env.example`, no committed `.env` | PARTIAL | Yes (`.env.example`, gitleaks config) | Run history/repository secret audit and record result; keep `uv.lock` uncommitted. |
| Issue-first traceability and linked PRs | PARTIAL | Yes (issue/PR traceability workflows and audit docs) | Audit merged/open PR coverage; create labeled issues before any new change. |
| `README.md` with product, architecture, quickstart and truthful URLs | PARTIAL | Yes | Update only verified local/alternative-domain URLs; mark live deployment as human verification where absent. |
| `AGENTS.md` / `CLAUDE.md` harness | PARTIAL | Both exist in reference; only `AGENTS.md` exists here | Keep `AGENTS.md` authoritative; add `CLAUDE.md` only if the team actually uses it. |
| Product track, competitor benchmark and kill/pivot criteria | DONE | Yes (`PRODUCT.md`, competitor docs) | Preserve QazCord-specific Track B evidence; do not import reference prose or numbers. |
| gstack office-hours, CEO, design and engineering review outputs | DONE | Yes | Verify links/statuses and list decisions/cuts in final report. |
| 15 genuine Mom Test interviews and synthesis | PARTIAL | Yes | Existing artifacts claim 15 records, but authenticity and ICP status require human defense; list as evidence requiring team ownership. |
| Three AI-era demand/WTP proofs | PARTIAL | Yes (validation/audit structure) | Inventory which proofs have real evidence; mark missing experiments as `TODO(team): fill with real data`. |
| 20 external users or 5 pilot teams and instrumented funnel | MISSING | Yes (funnel/pilot documentation structure) | Do not fabricate traction; add an explicit real-data TODO and evidence checklist. |
| Three post-launch <24h feedback-to-ship cycles | PARTIAL | Yes (`CHANGELOG.md`, iteration evidence structure) | Validate each cycle against real issue/PR timestamps; mark unsupported cycles not run. |
| Unit economics at 1K/10K/100K, ARPU, margin and CAC payback | PARTIAL | Yes (table structure) | Keep assumptions and official-price citations; mark revenue and measured usage as unverified. |
| Versioned PRD with acceptance criteria | DONE | Yes | Reconcile stale status text only through a separate issue. |
| Versioned architecture and data model | DONE | Yes | Audit documented `done/partial/not started` claims against code. |
| OpenAPI 3.1 single source and generated frontend types | PARTIAL | Yes (`docs/specs/openapi.yaml`, export/check scripts) | Run drift auditor and regenerate types only in a new issue/branch. |
| ADRs and repository context boundaries | PARTIAL | Yes (`docs/adr`, `CLAUDE.md`) | Add ADRs only for real decisions; do not copy reference material. |
| 10+ external GitHub skills with usage evidence | PARTIAL | Yes (`docs/agents/SKILLS_INVENTORY.md`, logs) | Verify each source URL and evidence; remove unsupported claims. |
| 2–3 custom QazCord skills | DONE | Yes (custom skill packages) | Keep current custom skills and document their actual runs. |
| Managed persisted orchestrator graph | PARTIAL | Yes (`orchestrator/graph.py`, `state.py`, Telegram tests) | Current persistence/budgets/tests exist; live model, GitHub, isolated execution and deploy adapters remain unverified. |
| Phone text/voice → issue → orchestrator → PR/dev deploy | PARTIAL | Yes (`orchestrator/telegram_bot.py`) | Current Telegram contract is mocked/partially wired; connect dispatcher and document no-live-run status. |
| Three resilient external API integrations | PARTIAL | Yes (adapter/retry test patterns) | Inventory S3/R2, LiveKit and Telegram; add explicit timeout/retry/circuit-breaker evidence only where implemented. |
| Webhook signatures and idempotency | PARTIAL | Yes | LiveKit/Telegram signatures and message idempotency are tested; Telegram production worker and all external retries remain incomplete. |
| Backend/frontend unit, integration and E2E tests | PARTIAL | Yes (backend/frontend/E2E workflow structure) | Run complete local suite; report unavailable external/browser checks honestly. |
| CI lint, typecheck, tests, OpenAPI drift, gitleaks and Trivy | PARTIAL | Yes (separate workflows and scan jobs) | Confirm current workflow jobs and add only missing gates through labeled issues. |
| Hardened multi-stage backend/frontend images | PARTIAL | Yes (backend/frontend Dockerfiles) | Backend Dockerfile is absent here; add only if required by a labeled infra issue. |
| Kustomize/Helm dev-prod separation, probes, resources, HPA and PDB | PARTIAL | Yes (base/overlays and components) | Probes/resources/Kustomize exist; verify HPA/PDB and environment separation, without claiming cluster proof. |
| Terraform VPC/EKS/RDS/Redis/ECR/secrets/DNS and remote lock | PARTIAL | Yes (AWS Terraform modules and state-lock examples) | Validate `fmt/validate/plan` with real AWS access; mark plan/cluster outputs not run when unavailable. |
| Ingress rate limits, headers, TLS and WebSocket routing | PARTIAL | Yes (K8s ingress and values) | Keep alternative-domain/localhost wording; verify rendered manifests and live DNS/TLS only manually. |
| OpenTelemetry traces, metrics, logs, RED/USE dashboards and alerts | PARTIAL | Yes (LGTM, collector, alerting and on-call manifests) | Current templates and instrumentation exist; live dashboard data, SQL spans and phone alert delivery need cluster evidence. |
| Backup/restore drill, five runbooks, postmortem and FinOps | PARTIAL | Yes | Existing documents are honest templates; run real drill/chaos/cost collection or leave `not run`. |
| Seven-tier 1K–100K user-interaction load suite, browser + protocol | PARTIAL | Yes (k6 protocol/browser suites and results) | Current QazCord harness is parameterized but all tiers are marked `not run`; never copy reference measurements. |
| Load bottleneck and before/after tuning evidence | MISSING | Yes (reference has result directories and tuning logs) | Requires real QazCord runs and telemetry; otherwise keep a structured TODO. |
| AI On-Call read-only diagnostic packet | MISSING | Yes (`infra/k8s/observability/oncall.yaml`, docs) | Add only a minimal documented design or explicitly mark not implemented; no fabricated incident. |
| Real alternative-domain deployment and HTTPS proof | PARTIAL | Yes (domain/TLS evidence structure) | Record the actual domain if the team has one; otherwise use localhost/placeholder and mark human verification. |
| Presentation PDF and three ≤3-page info documents | PARTIAL | Yes (deck/build structure) | `presentation/final_presentation.pdf` is absent here; create only from verified evidence and list missing screenshots/results. |
| Moodle `.txt` containing public repository URL | MISSING | Yes (submission guidance) | Team must create/upload the file manually; do not commit secrets or private links. |

## Reference structures inspected

The read-only reference contains analogous structures for `CLAUDE.md`, orchestrator graph/state/Telegram adapters, backend and frontend Dockerfiles, Kustomize/Terraform, OTel manifests, CI workflows, k6 browser/protocol scripts, runbooks, presentation outputs, and audit matrices. It also contains project-specific prose, measurements, screenshots, names, URLs and load results that are not evidence for QazCord and must not be copied.

## Immediate blockers / real-data TODOs

1. No live evidence was created by this audit. Interviews, external users, payment/WTP proof, domain/DNS/TLS, cluster dashboards, phone alerts, chaos drills, load tiers, cloud cost, and presentation screenshots require human-run evidence.
2. The repository has no `docs/TODO_REAL_DATA.md`; creating that inventory is a separate implementation task after priority confirmation.
3. The current requirements file still describes `.kz`, while the task instruction says the instructor allows an alternative domain or localhost. Any later implementation must document that decision explicitly rather than claim `.kz` compliance.

## Audit boundary

This file is the complete audit deliverable for issue #144. No application code, infrastructure manifest, workflow, secret, or external service was changed during the audit.
