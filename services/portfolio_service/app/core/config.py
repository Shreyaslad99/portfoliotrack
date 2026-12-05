from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Portfolio service settings loaded from environment variables."""

    app_name: str = "PortfolioTrack Portfolio Service"
    database_url: str = "sqlite:///./portfolio_dev.db"
    market_service_url: str = "http://localhost:8003"
    market_timeout_seconds: float = 5.0

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
