# Product Track, Competitor Benchmark & Track B Scope Conflict

**Date:** 2026-12-15  
**Track:** **Track B** (1M+ user proven category: Team Chat & Voice Community Hub — Discord / Slack)  
**Related:** [office-hours.md](./office-hours.md), [ceo-review.md](./ceo-review.md), [PRD.md](../specs/PRD.md)

---

## 1. Benchmark 3 Competitors

> Примечание: показатели, не раскрытые в официальных публичных источниках, честно помечены как **«нет данных»**.

| Критерий | Discord | Slack | Element (Matrix) |
|---|---|---|---|
| **Цены** | Бесплатный базовый тариф; **Nitro Basic:** `$2.99/мес` (`$29.99/год`); **Nitro:** `$9.99/мес` (`$99.99/год`) | Бесплатный тариф (90-дневная история); **Pro:** `$8.75/польз./мес` (или `$7.25/мес` при оплате за год); **Business+:** `$18.00/польз./мес` (или `$15.00/мес` при оплате за год) | **Community Edition:** бесплатно (self-hosted AGPL); **Enterprise / Sovereign:** по индивидуальному запросу (`нет данных` в публичном прайсе) |
| **Онбординг** | Инвайт-ссылка в браузере/приложении, регистрация по email, выбор сервера/каналов; полноценный опыт часто упирается в установку тяжёлого Electron-клиента | Создание workspace по email, приглашение коллег по ссылке/домену, web + desktop + mobile | Выбор homeserver (`matrix.org` или свой), регистрация/SSO, верификация ключей E2EE |
| **Удержание (Retention)** | `нет данных` (публичные метрики D7/D30 не раскрываются) | `нет данных` (актуальные публичные метрики удержания после покупки Salesforce не раскрываются) | `нет данных` (публичные метрики удержания не раскрываются) |
| **Unit-экономика** | `нет данных` (частная компания; ARPU/CAC/gross margin не раскрываются) | `нет данных` (в составе Salesforce отдельная unit-экономика не раскрывается) | `нет данных` (частная компания; маржинальность и CAC не раскрываются) |
| **Источники** | [discord.com/nitro](https://discord.com/nitro) | [slack.com/pricing](https://slack.com/pricing) | [element.io/pricing](https://element.io/pricing) |

---

## 2. Конфликт Трека B с вырезанным scope V1

По критериям **Трека B (Discord / Slack)** от продукта ожидаются 5 ключевых возможностей. Ниже зафиксирован конфликт между ними и решениями из [ceo-review.md](./ceo-review.md) / [PRD.md](../specs/PRD.md):

| Требование Трека B | Статус в V1 / коде | Конфликт с вырезанным scope V1 |
|---|---|---|
| **Threads** (треды / ветки обсуждений) | `not started` | **Прямой конфликт:** в [ceo-review.md](./ceo-review.md) и [PRD.md](../specs/PRD.md) *Threaded Replies & Forum Channels* явно вырезаны из V1 ради простоты схемы и UI (оставлен только плоский список сообщений и опциональный `reply_to_id`). |
| **Presence** (онлайн-статусы участников) | `not started` | **Частичный конфликт:** ключи `presence:user:{id}` и событие `PRESENCE_UPDATE` заложены в [ARCHITECTURE.md](../specs/ARCHITECTURE.md) и [DATA_MODEL.md](../specs/DATA_MODEL.md), но в `src/webfront/` и UI ещё не реализованы. |
| **Full-text search** (полнотекстовый поиск) | `not started` | **Прямой конфликт:** не включён в V1 Walking Skeleton ([PRD.md](../specs/PRD.md)) и отсутствует в API/БД (нет `tsvector`/GIN-индексов и эндпоинта поиска). |
| **RBAC** (ролевая модель доступа) | `done` (V1 3-tier) | **Частичный конфликт:** 3-уровневый RBAC (`OWNER`, `MODERATOR`, `MEMBER`) реализован в [guilds.py](../../src/webfront/guilds.py), но гранулярная 40-флаговая матрица прав вырезана в [ceo-review.md](./ceo-review.md). |
| **Bot & Webhook API** | `partial` | **Прямой конфликт:** сторонний Bot SDK, OAuth2-приложения и пользовательские исходящие webhook'и серверов вырезаны из V1 в [ceo-review.md](./ceo-review.md). Реализованы только first-party Telegram link/webhook и LiveKit webhook в [integrations.py](../../src/webfront/integrations.py). |

**Вывод:** Для полного соответствия **Треку B** после стабилизации V1 Walking Skeleton необходимо вернуть в V2-план как минимум **Threads**, **Presence**, **Full-text search** и **Outgoing Webhooks / Bot API** (либо явно согласовать с преподавателем/командой их статус в рамках вертикального среза V1).
