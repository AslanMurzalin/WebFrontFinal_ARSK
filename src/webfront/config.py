from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    app_env: str = "dev"
    database_url: str = "postgresql+asyncpg://webfront:webfront_dev@localhost:5432/webfront"
    redis_url: str = "redis://localhost:6379/0"
    jwt_secret: str = "dev-secret-change-me"
    voice_provider: str = "mock"
    storage_provider: str = "mock"
    telegram_provider: str = "mock"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
