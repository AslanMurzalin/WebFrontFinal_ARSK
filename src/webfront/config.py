from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_DEV_SECRET_DEFAULTS: dict[str, str] = {
    "jwt_secret": "dev-secret-change-me",
    "livekit_api_secret": "devsecret-at-least-32-bytes-long-key",
    "telegram_webhook_secret": "dev-telegram-webhook-secret",
    "s3_secret_key": "minioadmin",
}


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_env: str = "dev"
    cors_origins: str = ""
    database_url: str = "postgresql+asyncpg://webfront:webfront_dev@localhost:5432/webfront"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = "dev-secret-change-me"
    voice_provider: str = "mock"
    livekit_url: str = "ws://localhost:7880"
    livekit_api_key: str = "devkey"
    livekit_api_secret: str = "devsecret-at-least-32-bytes-long-key"
    storage_provider: str = "mock"
    s3_bucket: str = "webfront-media"
    s3_endpoint_url: str = "http://localhost:9000"
    s3_access_key: str = "minioadmin"
    s3_secret_key: str = "minioadmin"
    s3_region: str = "us-east-1"
    telegram_provider: str = "mock"
    telegram_bot_username: str = "webfront_dev_bot"
    telegram_webhook_secret: str = "dev-telegram-webhook-secret"
    telegram_allowed_user_ids: str = ""
    auth_register_rate_limit: int = 3
    otel_exporter_otlp_endpoint: str = ""
    otel_service_name: str = "webfront"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    @model_validator(mode="after")
    def validate_prod_secrets(self) -> "Settings":
        """Refuse to start in prod if any critical secret is a dev default or < 32 chars."""
        if self.app_env != "prod":
            return self
        for field, default_val in _DEV_SECRET_DEFAULTS.items():
            value = getattr(self, field)
            if value == default_val or len(value) < 32:
                raise ValueError(
                    f"In prod, {field} must not equal its dev default and must be at least 32 characters"
                )
        return self

    def parsed_cors_origins(self) -> list[str]:
        """Parse comma-separated CORS_ORIGINS, rejecting wildcard '*'."""
        origins = [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
        if "*" in origins:
            raise ValueError("Wildcard '*' is not allowed in CORS_ORIGINS when credentials are enabled")
        return origins

    def parsed_telegram_allowed_user_ids(self) -> set[int]:
        """Parse Telegram sender IDs configured as a comma-separated allowlist."""
        try:
            return {int(value.strip()) for value in self.telegram_allowed_user_ids.split(",") if value.strip()}
        except ValueError as exc:
            raise ValueError("TELEGRAM_ALLOWED_USER_IDS must contain comma-separated integer IDs") from exc


settings = Settings()
