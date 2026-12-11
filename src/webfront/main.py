from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from redis.asyncio import from_url as redis_from_url
from sqlalchemy import text
from sqlalchemy.ext.asyncio import create_async_engine

from webfront.auth import router as auth_router
from webfront.config import settings
from webfront.db import Base, engine
from webfront.guilds import router as guilds_router
from webfront.integrations import router as integrations_router
from webfront.messages import router as messages_router
from webfront.storage import ensure_bucket_ready
from webfront.ws import broadcaster, router as ws_router


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Ensure DB tables and S3 bucket exist on startup in dev/local environments."""
    await broadcaster.start()
    _app.state.rate_limit_redis = broadcaster.redis_client
    try:
        try:
            async with engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
                if conn.dialect.name == "postgresql":
                    await conn.execute(
                        text("ALTER TABLE guilds ADD COLUMN IF NOT EXISTS voice_node_url TEXT")
                    )
        except Exception:
            pass
        try:
            ensure_bucket_ready()
        except Exception:
            pass
        yield
    finally:
        _app.state.rate_limit_redis = None
        await broadcaster.stop()


app = FastAPI(
    title="Lightweight Community & Voice Hub API",
    version="1.0.0",
    openapi_url="/api/v1/openapi.json",
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origin_regex=r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)(:\d+)?$",
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(auth_router)
app.include_router(guilds_router)
app.include_router(messages_router)
app.include_router(integrations_router)
app.include_router(ws_router)


@app.get("/api/v1/healthz")
async def healthz() -> dict[str, str]:
    """Liveness probe."""
    return {"status": "ok"}


@app.get("/metrics", response_class=PlainTextResponse)
async def metrics() -> str:
    """Minimal Prometheus-compatible metrics endpoint."""
    return "# HELP webfront_up Service up indicator\n# TYPE webfront_up gauge\nwebfront_up 1\n"


@app.get("/api/v1/readyz")
async def readyz(response: Response) -> dict[str, str]:
    """Readiness probe verifying PostgreSQL and Redis connectivity."""
    engine = create_async_engine(settings.database_url, pool_pre_ping=True)
    redis_client = redis_from_url(settings.redis_url)
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        await redis_client.ping()
        return {"status": "ok"}
    except Exception:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "degraded"}
    finally:
        await redis_client.aclose()
        await engine.dispose()
