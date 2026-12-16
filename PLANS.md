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
- **Telegram (`partial`):** генерация кода привязки, signed webhook, text/voice mock-STT intake contract есть; таблица `telegram_links`, async Redis worker, live bot/STT and preview/PR callbacks — `not started` / `needs human`.

---

## Открытые issues по приоритету

Проверяемый список и аудит PR/веток ведётся в [docs/agents/ISSUE_PLAN.md](docs/agents/ISSUE_PLAN.md). Issue #74 закрыт после merge PR #82. Issue #75 (текущая работа) имеет рабочее ядро оркестратора; до закрытия ему нужны полный QA, миграционный check и PR.

1. **Security #73:** независимый QA и merge существующего PR #81.
2. **Feature #75:** оркестратор — persisted graph, бюджеты, retry/lease, worktree и GitHub PR adapter реализованы; live provider/deploy execution остаётся `needs human`.
3. **Feature #76:** Telegram Phone-to-Dev + STT через mocked contracts; live bot credentials и deploy остаются `needs human`.
4. **Infrastructure #77:** OTel propagation/logs/dashboards/alerts через конфигурацию и тесты.
5. **Infrastructure #79:** Ingress/cert-manager/TLS/rate limits; реальный домен и SSL Labs proof остаются `needs human`.
6. **Load test #78:** k6 + browser suite; семь реальных прогонов и OTel screenshots остаются `not run` без окружения.
7. **Docs #80:** factual runbooks/templates; interviews, costs, drills, postmortem и PDF оформлять только по проверенным результатам.

## QA и внешние проверки

Не публиковать выдуманные внешние результаты. Для домена/SSL Labs, боевых нагрузочных запусков, реальных CusDev интервью, аварийных учений, облачных deployment и финальной презентации нужны действия человека; код, конфигурация, mock-контракты и точные инструкции можно подготовить в соответствующих issue PR.

---

## Правило работы по задачам
1. Issue с тегами (`Goal`, `Acceptance criteria`, `Out of scope`, `Constraints`).
2. Изолированная ветка от `main` (не пушить в `main` напрямую).
3. Проверенный PR с `Closes #<id>`, `Engineer Comment` и независимый `QA Verdict: PASS`.
