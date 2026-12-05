from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """API Gateway settings loaded from environment variables."""

    app_name: str = "PortfolioTrack API Gateway"
    auth_service_url: str = "http://localhost:8001"
    portfolio_service_url: str = "http://localhost:8002"
    market_service_url: str = "http://localhost:8003"
    jwt_secret: str = "dev-insecure-secret-change-me"
    jwt_algorithm: str = "HS256"
    proxy_timeout_seconds: float = 10.0
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    """Return cached settings instance."""
    return Settings()
