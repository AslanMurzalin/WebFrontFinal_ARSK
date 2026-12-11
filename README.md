# WebFront

Лёгкий чат для сообществ: FastAPI, PostgreSQL, Redis и Next.js. Локальные зависимости запускаются через Docker Compose.

## Локальный запуск (Windows / PowerShell)

Нужны Docker Desktop, Python 3.14+, [uv](https://docs.astral.sh/uv/) и Node.js 22+.

Из корня проекта:

```powershell
Copy-Item .env.example .env
docker compose up -d --wait postgres redis livekit s3
uv sync --dev
uv run alembic upgrade head
uv run uvicorn webfront.main:app --app-dir src --reload
```

В другом окне PowerShell запусти фронтенд:

```powershell
Set-Location frontend
npm ci
npm run dev
```

Открой <http://localhost:3000>. API-документация доступна на <http://localhost:8000/docs>, readiness-проверка — <http://localhost:8000/api/v1/readyz>.

## База данных и миграции

Для новой базы всегда выполняй `uv run alembic upgrade head` до запуска API. Посмотреть текущую ревизию и историю можно командами:

```powershell
uv run alembic current
uv run alembic history
```

Чтобы безопасно подключить существующую локальную базу, сначала сделай её резервную копию. Затем отметь её текущую схему как исходную ревизию и примени следующие миграции:

```powershell
uv run alembic stamp fa9ee6c4e919
uv run alembic upgrade head
```

Baseline-команда не меняет таблицы или данные. Используй её только для базы, созданной предыдущей версией приложения и содержащей все восемь ожидаемых таблиц. Следующая миграция добавит `guilds.voice_node_url`, если его ещё нет. Для пустой базы `stamp` не нужен.

## Проверки

```powershell
uv run pytest
Set-Location frontend
npm run test:realtime
npm run build
```

Проверить миграции и соответствие моделей БД можно через `uv run alembic check` после `upgrade head`.
