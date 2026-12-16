from pathlib import Path

import yaml

from webfront.config import Settings


def test_render_postgres_urls_use_asyncpg_driver() -> None:
    assert Settings(database_url="postgres://user:pass@db.example:5432/app").database_url == (
        "postgresql+asyncpg://user:pass@db.example:5432/app"
    )
    assert Settings(database_url="postgresql://user:pass@db.example:5432/app").database_url == (
        "postgresql+asyncpg://user:pass@db.example:5432/app"
    )


def test_render_blueprint_defines_preview_stack_without_committed_secrets() -> None:
    blueprint = yaml.safe_load(Path("render.yaml").read_text(encoding="utf-8"))
    services = {service["name"]: service for service in blueprint["services"]}

    assert set(services) == {
        "qazcord-api-preview",
        "qazcord-web-preview",
        "qazcord-preview-redis",
    }
    assert services["qazcord-api-preview"]["healthCheckPath"] == "/api/v1/healthz"
    assert services["qazcord-api-preview"]["plan"] == "free"
    assert services["qazcord-preview-redis"]["plan"] == "free"
    assert blueprint["databases"][0]["plan"] == "free"

    backend_env = {
        item["key"]: item
        for item in services["qazcord-api-preview"]["envVars"]
    }
    assert backend_env["DATABASE_URL"]["fromDatabase"]["property"] == "connectionString"
    assert backend_env["REDIS_URL"]["fromService"]["property"] == "connectionString"
    for secret_name in ("JWT_SECRET", "LIVEKIT_API_SECRET", "TELEGRAM_WEBHOOK_SECRET", "S3_SECRET_KEY"):
        assert backend_env[secret_name].get("generateValue") is True
