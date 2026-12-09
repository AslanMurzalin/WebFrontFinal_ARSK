# AGENTS.md — Project Rules & Engineering Harness

All contributors and AI agents working in this repository must follow these rules.

---

## 1. Work with Repo & Git
- **Deadline:** **17 December, 23:59** (hard cutoff; automated audit checks commit timestamps—commits after this do not count).
- **Issue-First Rule:** 100% of changes (docs, specs, code, skills, infra, tests, presentation) must be tied to a **properly labeled GitHub Issue** (e.g., `product`, `spec`, `feature`, `bug`, `ai-agent`, `skills`, `e2e-test`, `integration-test`, `load-test`, `infra`, `security`, `phone-triggered`, `docs`). **No properly tagged issue = does not count.**
- **Branching & PRs:** Never push directly to `main`. Work in isolated branches or git worktrees and merge via evidence-rich PRs referencing the issue (`Closes #<id>` or `Refs #<id>`).
- **Zero Secrets:** Never commit `.env` files, API keys, passwords, private keys, or cloud credentials anywhere in the repo, git history, or Docker images. Commit `.env.example` templates only and run `gitleaks` before commits and in CI.
- **Team & Accountability:** 4-person team (3 requires instructor approval; no solo). Every member must commit, use AI-native workflows, and be able to explain their own work during the 3-minute individual Q&A.

---

## 2. Product & Validation Before Code
- **No "Vibe Coding":** Do not jump into application code until market demand and specs are validated and documented in `docs/product/`.
- **Product Track:**
  - **Track A (Preferred):** Pick a verified revenue startup from `trustmrr.com` and build a sharper niche, localized KZ/CIS, or AI-native competitor (not a blind clone).
  - **Track B:** Pick one of the 20 proven 1M+ user categories and build a deep, production-grade vertical slice tackling its core domain complexity (not a toy CRUD clone).
- **`gstack` Reviews:** Run `/office-hours`, `/plan-ceo-review`, `/plan-design-review`, and `/plan-eng-review` (or equivalent) before coding. Save outputs in `docs/product/` (`office-hours.md`, `ceo-review.md`, `design-review.md`, `eng-review.md`) and document what was cut or changed.
- **Customer Development (*The Mom Test*):**
  - Conduct **>= 15 real ICP interviews** (friends/family/classmates who aren't genuine ICP users do not count).
  - Never pitch first; ask about specific past events; **no hypothetical questions**; seek real commitments (follow-up, intro, pilot, deposit).
  - Save `docs/product/cusdev-script.md`, `docs/product/cusdev-log.md`, and `docs/product/cusdev-synthesis.md`.
- **AI-Era Demand & WTP Proof (pick >= 3 of 6):**
  1. Anti-Wrapper / Kill-the-Prompt test (why 30s in ChatGPT/Claude cannot replicate it).
  2. Smoke test / fake-door landing page with real pricing tiers & high-intent actions.
  3. Concierge / Wizard-of-Oz pilot for **5 real users** before automating.
  4. AI-powered pain mining of **100+ real complaints** (1–3 star reviews on G2, App Store, 2GIS, Reddit, Trustpilot, Telegram).
  5. Paid micro-distribution (\$20–\$50) or **100 targeted cold DMs/emails** with metrics.
  6. Pre-launch pricing/payment proof (>= 3 LOIs, paid deposits, or weekly design partners).
- **Lifecycle & Traction:**
  - Benchmark 3 competitors + define explicit **Kill/Pivot Criteria** (pivot if CusDev invalidates the idea).
  - Ship a scoped **V1 (7-Day Walking Skeleton)** early; every feature must trace to a validated pain.
  - Onboard **>= 20 real external users** (or **5 active B2B/prosumer pilot teams**) with an instrumented funnel (`UTM -> Landing -> Signup -> Core "Aha!" -> Day-7 Retention`).
  - Document `docs/product/unit-economics.md` (LLM + API + infra cost at 1K, 10K, 100K users vs. ARPU, gross margin, CAC payback) + **>= 1 built-in growth loop**.
  - Run **>= 3 `< 24h` post-launch iteration cycles** announced in `CHANGELOG.md`.

---

## 3. Specs & Architecture
- **Specification-Driven:** Maintain versioned specs in `docs/specs/`: `PRD.md`, `ARCHITECTURE.md`, `DATA_MODEL.md`, and acceptance criteria.
- **OpenAPI Single Source of Truth:** Maintain `docs/specs/openapi.yaml` (**OpenAPI 3.1**) as the contract between backend and frontend. Auto-generate typed clients/validators; CI must fail on schema drift (OpenAPI, frontend types, DB migrations, or acceptance tests).
- **Architecture Decisions:** Record major technical choices in `docs/adr/`.

---

## 4. Web, Backend & External APIs
- **Core Complexity:** Implement real domain logic (state machines, concurrency/locks, multi-tenancy, real-time sync, etc.), not basic CRUD.
- **External APIs (>= 3 non-trivial):** Integrate at least 3 real APIs central to product value (e.g., Payments, AI/Speech/Vision, Auth, Messaging, Geo/Maps, Storage/Calendar). Static demo APIs do not count.
- **API Resilience Standards:**
  - Explicit timeouts, retries with exponential backoff + jitter, and circuit breakers / graceful degradation.
  - Webhook signature verification and idempotency keys where applicable.
  - Deterministic mocks and contract tests in CI (never depend on live third-party networks in CI).
- **Data Layer:** Managed PostgreSQL with **connection pooling** (PgBouncer / RDS Proxy), Redis/Async Queue for heavy/external jobs, and forward-only zero-downtime pre-deploy migrations.

---

## 5. AI Agents, Orchestrator & Skills
- **Skills Ecosystem:**
  - Install and actively use **>= 10 open-source GitHub `SKILL.md` skills**. Document source URL, purpose, and real usage evidence (PRs, logs, artifacts) in `docs/agents/SKILLS_INVENTORY.md`.
  - Build **2–3 custom `SKILL.md` packages** in `.agents/skills/` (or `.claude/skills/`) with triggers, workflows, checklists, and helper scripts.
- **Managed Multi-Agent Orchestrator:**
  - Build a state-persisted graph runner (e.g., LangGraph, Temporal, Mastra, or custom state graph) with nodes:
    `Intake & Necessity Validator -> PM & Spec -> Architect/Eng Review -> Dev (Isolated Branch Loop) -> QA & Security -> Auto-Deploy to DEV + PR Evidence -> Human Approval Gate -> Promote to PROD`.
  - Enforce durable run logs (timings, transitions, tokens, `$` cost), hard retry/token/cost budgets, isolated branch/worktree execution, automatic GitHub Issue creation/linking, and evidence-rich PRs.
- **Phone-to-Dev Pipeline:**
  - Trigger features/fixes from a phone (text or voice via Telegram/WhatsApp/Slack + STT) -> runs full orchestrator -> deploys to `dev.<yourdomain>.kz` -> replies with preview URL, PR link, test summary, and token/cost report.
  - Save full run logs, `phone-triggered` GitHub Issue, PR link, and phone screenshots in `presentation/dev-info.md`.
- **AI On-Call Responder:**
  - Strictly **read-only** agent triggered on `prod` outage/SLO alerts; inspects OTel logs/traces/metrics + recent Git commits and attaches a diagnostic packet to the phone alert.
- **AI FinOps & Evals:**
  - Track token usage, retry loops, failure rates, and **`$/feature`** across orchestrator runs.
  - If the product uses AI features, maintain a golden test dataset and run automated CI evals (accuracy, grounding, latency, hallucination checks).

---

## 6. Testing, Load Simulation & Quality Gates
- **Loop Engineering:** Every coding task must run a bounded verification loop: lint, strict typecheck, dead-code check, SAST (`Semgrep`/`CodeQL`), `gitleaks`, cyclomatic complexity limits, unit, integration, contract, and headless E2E tests.
- **TDD Bug-to-Regression:** Bugs (from phone or prod alerts) must first produce a **reproducing failing test**, verify failure, fix, and verify green before PR creation.
- **Red-Team QA:** Run an adversarial security/chaos subagent on PRs to probe for IDOR/broken auth, SQLi/XSS, race conditions, rate-limit bypass, and broken business invariants.
- **Progressive Load Testing (1K -> 100K Users):**
  - Test all **7 tiers**: `1,000 -> 5,000 -> 10,000 -> 25,000 -> 50,000 -> 75,000 -> 100,000` users.
  - **Benchmarking `GET /health` is strictly forbidden.**
  - Build a **separate, configurable user-simulation suite** combining **real browser/UI interactions** (LCP/INP, clicking, typing, form submits) with protocol-level VUs at high scale (e.g., `k6/browser` + `xk6-subcommand-agent`, `artillery-engine-playwright`, or Locust/Playwright).
  - Parameterize by tier, ramp-up, arrival rate, weighted personas, auth tokens, think times, Little's Law math, and sandbox/mock switches for metered APIs.
  - Document all 7 tiers, OTel screenshots, and a **Bottleneck & Tuning Log** (exact bottlenecks, fixes, before/after graphs) in `docs/load-testing/REPORT.md`.

---

## 7. Infrastructure, Domain & SRE
- **Kazakhstan Domain (`.kz`):** Register a real `.kz` domain with separated DNS (`yourdomain.kz`/`app.`, `api.`, `dev.`, `obs.`/`grafana.`, plus `SPF`/`DKIM`/`DMARC` if sending email).
- **HTTPS Everywhere:** Automated TLS across all subdomains, HTTP->HTTPS redirect, TLS 1.2/1.3 only, HSTS, auto-renewal, and **A or A+ on SSL Labs** (`docs/infra/tls-proof.png`).
- **Reverse Proxy / Ingress:** NGINX / Traefik / Envoy / Caddy / ALB+NGINX enforcing host/path routing, per-IP & per-route rate limits, body size caps, security headers, Gzip/Brotli, and WS/SSE pass-through.
- **Containers & Kubernetes:** AWS ECR + EKS (or approved equivalent). Multi-stage hardened Dockerfiles (minimal base, non-root, pinned tags/digests, `.dockerignore`), **Trivy/Grype** CI scan blocking critical CVEs, Helm/Kustomize with `dev`/`prod` separation, `liveness`/`readiness`/`startup` probes, CPU/memory requests & limits, **HPA**, and **PDB**.
- **Observability (OpenTelemetry):** ADOT or LGTM/SigNoz/Honeycomb/Grafana Cloud with end-to-end `trace_id` propagation, structured JSON logs with `trace_id` & `user_id` (zero PII/secrets), live **RED** & **USE** dashboards, and SLO alerts wired to phone + AI On-Call Responder.
- **100% IaC & Supply Chain:** Provision all cloud infra in `infra/` via Terraform/OpenTofu/Pulumi with remote state locking and PR `plan` previews (**zero ClickOps**). Use Secrets Manager/ESO/Sealed Secrets/Vault and **GitHub Actions OIDC** (no static cloud keys).
- **Zero-Downtime CI/CD & Backups:** Rolling/canary/blue-green deploys with auto-rollback on failed readiness or error spikes. Automated daily DB backups + documented restore drill (`docs/infra/backup-restore-drill.md`).
- **Chaos Game Day & FinOps:** Run **>= 2 controlled failure drills** (graceful degradation, phone alert **< 2 min**, accurate AI On-Call diagnosis), write `docs/infra/postmortem-01.md` and `docs/infra/RUNBOOKS.md` (top 5 failure modes), configure WAF/DDoS + billing alerts, and document `docs/infra/finops.md`.

---

## 8. Submission, Deliverables & Defense
- **Moodle Submission:** Upload a **`.txt` file** containing the **public GitHub repository URL** (never paste the link in Moodle comments).
- **Repository Checklist:**
  - `README.md` (overview, live `.kz` prod + dev URLs, architecture, quickstart)
  - `AGENTS.md`, `.env.example` (zero `.env` files), `.agents/skills/`
  - `docs/product/`, `docs/specs/`, `docs/adr/`, `docs/agents/`, `docs/load-testing/`, `docs/infra/`, `infra/`
  - `presentation/final_presentation.pdf` (7-min deck: Product, Architecture & AI Process, **1-Feature Demo only**, Infra & 1K–100K Load Results)
  - `presentation/product-info.md`, `presentation/dev-info.md`, `presentation/infra-info.md` (<= 3 pages each, for reference/grading only—do not present during the 7-min defense).
