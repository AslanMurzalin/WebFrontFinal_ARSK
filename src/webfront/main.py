from contextlib import asynccontextmanager
from collections.abc import AsyncIterator
import logging

from fastapi import FastAPI, Request, Response, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from sqlalchemy import text

from webfront.auth import router as auth_router, users_router
from webfront.config import settings
from webfront.db import engine
from webfront.guilds import router as guilds_router
from webfront.integrations import router as integrations_router
from webfront.messages import router as messages_router
from webfront.observability import TraceContextMiddleware, configure_json_logging, configure_otel, metrics_state
from webfront.storage import ensure_bucket_ready
from webfront.ws import broadcaster, router as ws_router

logger = logging.getLogger(__name__)
configure_json_logging()


@asynccontextmanager
async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
    """Start shared services; apply database migrations before starting the API."""
    await broadcaster.start()
    _app.state.rate_limit_redis = broadcaster.redis_client
    try:
        try:
            ensure_bucket_ready()
        except Exception:
            logger.exception("Object storage is unavailable; uploads may fail")
        yield
    finally:
        _app.state.rate_limit_redis = None
        await broadcaster.stop()


LOCAL_CORS_ORIGIN_REGEX = (
    r"^https?://(localhost|127\.0\.0\.1|192\.168\.\d+\.\d+|10\.\d+\.\d+\.\d+|"
    r"172\.(1[6-9]|2\d|3[01])\.\d+\.\d+)(:\d+)?$"
)


def configure_cors(target_app: FastAPI, origins: list[str], app_env: str = "dev") -> None:
    """Attach CORSMiddleware with explicit env origins (no '*') and dev-only local/LAN regex."""
    if "*" in origins:
        raise ValueError("Wildcard '*' is not allowed in CORS_ORIGINS when credentials are enabled")
    target_app.add_middleware(
        CORSMiddleware,
        allow_origins=origins,
        allow_origin_regex=LOCAL_CORS_ORIGIN_REGEX if app_env == "dev" else None,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )


app = FastAPI(
    title="Lightweight Community & Voice Hub API",
    version="1.0.0",
    openapi_url="/api/v1/openapi.json",
    lifespan=lifespan,
)
app.add_middleware(TraceContextMiddleware)
configure_cors(app, settings.parsed_cors_origins(), app_env=settings.app_env)
configure_otel(
    app,
    settings.otel_exporter_otlp_endpoint,
    settings.otel_service_name,
    db_engine=engine.sync_engine,
)
app.include_router(auth_router)
app.include_router(users_router)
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
    requests = metrics_state["requests"]
    errors = metrics_state["errors"]
    duration = metrics_state["duration_ms"]
    return (
        "# HELP webfront_up Service up indicator\n# TYPE webfront_up gauge\nwebfront_up 1\n"
        f"webfront_http_requests_total {requests}\n"
        f"webfront_http_errors_total {errors}\n"
        f"webfront_http_duration_ms_sum {duration:.3f}\n"
    )


@app.get("/api/v1/readyz")
async def readyz(request: Request, response: Response) -> dict[str, str]:
    """Readiness probe verifying PostgreSQL and Redis connectivity."""
    redis_client = getattr(request.app.state, "rate_limit_redis", None) or broadcaster.redis_client
    if redis_client is None:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "degraded"}
    try:
        async with engine.connect() as conn:
            await conn.execute(text("SELECT 1"))
        await redis_client.ping()
        return {"status": "ok"}
    except Exception:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
        return {"status": "degraded"}
