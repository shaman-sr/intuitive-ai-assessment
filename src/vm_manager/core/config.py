"""
Application configuration via Pydantic Settings.

All config is loaded from environment variables (or a .env file).
This makes the app 12-factor compliant and easy to configure per environment.
"""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
    )

    # Application
    ENVIRONMENT: str = "development"
    LOG_LEVEL: str = "INFO"
    APP_NAME: str = "VM Manager API"
    APP_VERSION: str = "0.1.0"

    # Database — swap to PostgreSQL by changing this one line:
    # "postgresql+asyncpg://user:pass@localhost:5432/vm_manager"
    DATABASE_URL: str = "sqlite+aiosqlite:///./vm_manager.db"

    # Cloud Provider: "mock" | "openstack" | "aws"
    CLOUD_PROVIDER: str = "mock"

    # Mock Provider
    SIMULATE_DELAY_SECONDS: float = 2.0

    # Authentication (placeholder — JWT/OAuth2 on the roadmap)
    API_KEY: str = "dev-api-key-12345"


@lru_cache
def get_settings() -> Settings:
    """Cached settings singleton. Call this to access config anywhere."""
    return Settings()
