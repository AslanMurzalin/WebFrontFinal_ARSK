from pydantic_settings import BaseSettings, SettingsConfigDict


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
    auth_register_rate_limit: int = 3

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    def parsed_cors_origins(self) -> list[str]:
        """Parse comma-separated CORS_ORIGINS, rejecting wildcard '*'."""
        origins = [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]
        if "*" in origins:
            raise ValueError("Wildcard '*' is not allowed in CORS_ORIGINS when credentials are enabled")
        return origins


settings = Settings()
