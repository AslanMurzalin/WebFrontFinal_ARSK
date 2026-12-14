# PLANS.md — План и фактическое состояние проекта QazCord

**Цель:** Лёгкий, быстрый и стабильный аналог Discord (Track B) на стеке FastAPI, PostgreSQL, Redis, Next.js и LiveKit.  
**Дедлайн:** 17 декабря, 23:59.

---

## Что уже сделано (`done`)

### Этап 0 — Скиллы, продуктовые ревью и спецификации
- Установлены 11 скиллов `gstack` в `.agents/skills/` с воспроизводимым скриптом [setup-gstack.sh](.agents/skills/setup-gstack.sh), шимами в `.agents/skills/bin/` и тестом с пустым `HOME` ([clean-home-test.log](docs/agents/clean-home-test.log)), зафиксированы в [SKILLS_INVENTORY.md](docs/agents/SKILLS_INVENTORY.md).
- Проведены продуктовые/архитектурные ревью в `docs/product/`: [office-hours.md](docs/product/office-hours.md), [ceo-review.md](docs/product/ceo-review.md), [design-review.md](docs/product/design-review.md), [eng-review.md](docs/product/eng-review.md), [competitors-and-track.md](docs/product/competitors-and-track.md).
- Написаны и размечены по статусам (`done` / `partial` / `not started`) спецификации в `docs/specs/`: [PRD.md](docs/specs/PRD.md), [ARCHITECTURE.md](docs/specs/ARCHITECTURE.md), [DATA_MODEL.md](docs/specs/DATA_MODEL.md), [openapi.yaml](docs/specs/openapi.yaml).
- Зафиксировано ADR по пользовательским голосовым нодам: [0001-byo-voice-node.md](docs/adr/0001-byo-voice-node.md).

### Этап 1 — Backend, БД и миграции
- Поднят каркас FastAPI (`src/webfront/`): регистрация, вход, обновление и отзыв refresh-токенов (Argon2id + JWT + HttpOnly cookie).
- Реализованы гильдии (`Guild`), текстовые/голосовые каналы (`Channel`), 3-уровневый RBAC (`OWNER`, `MODERATOR`, `MEMBER`), атомарные инвайты и идемпотентные сообщения (`client_nonce` + монотонный `seq`).
- Подключены Alembic-миграции (`migrations/`) и локальный стек в [docker-compose.yml](docker-compose.yml) (PostgreSQL 16, Redis 7, LiveKit, RustFS/S3).
- Добавлен `/api/v1/readyz` на общих пулах SQLAlchemy и Redis (`src/webfront/main.py`).

### Этап 2 — Реалтайм-чат (WebSocket + Redis Pub/Sub)
- Реализован WebSocket-шлюз (`/ws`) с аутентификацией по `AUTH`-фрейму, `PING`/`PONG`, Redis Pub/Sub fan-out и событиями `RESYNC_REQUIRED`.
- На фронтенде реализованы `SequenceTracker` и `startRealtimeSocket` ([realtime.mjs](frontend/src/app/realtime.mjs)) с автоматическим backfill через `?after_seq=`.

### Этап 3 — Frontend на Next.js
- Собран 3-колоночный интерфейс на Next.js 15 + Tailwind CSS 4 (`AuthForm`, `GuildRail`, `ChannelSidebar`, `ChatStage`), вынесены хуки `useRealtimeMessages` и `useVoiceRoom`.
- Подключена генерация типов из OpenAPI ([openapi.d.ts](frontend/src/api/openapi.d.ts)) и строго типизированный клиент ([client.ts](frontend/src/api/client.ts)), а также HTTPS/WSS fallback ([urls.mjs](frontend/src/app/urls.mjs)).

### Этап 4 — Интеграции (текущее состояние)
- **LiveKit (`partial`):** выпуск токенов комнат, BYO `voice_node_url`, выбор микрофона, шумоподавление/эхоподавление и демонстрация экрана 720p/1080p работают; синхронизация участников через Redis и circuit breaker — `partial`/`not started`.
- **S3 / R2 (`done`):** presigned PUT URLs, загрузка изображений и файлов в чат, локальный RustFS S3-контейнер.
- **Telegram (`partial`):** генерация кода привязки и webhook-эндпоинт есть (пока на in-memory словаре); таблица `telegram_links` и асинхронный Redis worker с retry/backoff — `not started`.

---

## Что осталось сделать (Следующие шаги по `AGENTS.md`)

1. **Исправить OpenAPI drift-check в CI** (`.github/workflows/ci.yml`: путь при `working-directory: frontend` + `openapi-spec-validator`).
2. **Безопасность WebSocket и RBAC:** проверка доступа на `TYPING_START` и событиях каналов + TDD-тесты и Red-Team QA (IDOR/auth/rate-limit).
3. **E2E и Quality Gates:** настройка ESLint без интерактива, Playwright E2E-тесты, SAST (`Semgrep`/`Bandit`).
4. **Инфраструктура и деплой (`.kz`):** Terraform/IaC в `infra/`, hardened Dockerfiles + Trivy, K8s (Helm/Kustomize, `dev`/`prod`, HPA, PDB, PgBouncer), HTTPS/TLS 1.2/1.3 (SSL Labs A/A+).
5. **Telegram Worker, Phone-to-Dev и AI On-Call Responder:** БД-таблица `telegram_links`, async Redis queue, оркестратор с логами/`$/feature` и read-only AI On-Call Responder.
6. **Observability & Chaos Game Day:** OpenTelemetry (`trace_id`), RED/USE дашборды, SLO-алерты, >= 2 failure drills, `RUNBOOKS.md`, `postmortem-01.md`, `backup-restore-drill.md`, `finops.md`.
7. **Нагрузочное тестирование (1K -> 100K VUs):** `k6` + `k6/browser` по 7 тирам (без `/health`-бенчмарков) и отчёт `docs/load-testing/REPORT.md`.
8. **Кастомные скиллы, CusDev и защита:** 2–3 кастомных `SKILL.md`, >= 15 реальных CusDev-интервью, WTP proof, `unit-economics.md`, `CHANGELOG.md`, `presentation/final_presentation.pdf` и `*-info.md`.

---

## Правило работы по задачам
1. Issue с тегами (`Goal`, `Acceptance criteria`, `Out of scope`, `Constraints`).
2. Изолированная ветка от `main` (не пушить в `main` напрямую).
3. Проверенный PR с `Closes #<id>`, `Engineer Comment` и независимый `QA Verdict: PASS`.
