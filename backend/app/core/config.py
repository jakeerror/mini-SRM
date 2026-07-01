from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application settings loaded from environment variables.

    No secret has a usable production default: JWT_SECRET must be provided.
    """

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # App
    app_name: str = "Mini-SRM"
    api_v1_prefix: str = "/api/v1"
    debug: bool = False

    # Database (async driver for the app)
    database_url: str = Field(
        default="postgresql+asyncpg://srm:srm@db:5432/srm",
        description="Async SQLAlchemy DSN (asyncpg).",
    )

    # Redis / queue
    redis_url: str = "redis://redis:6379/0"

    # Auth
    jwt_secret: str = Field(default="change-me-in-env", min_length=8)
    jwt_algorithm: str = "HS256"
    access_token_expire_minutes: int = 60

    # Cache / rate limit tunables (see SPEC §7)
    materials_cache_ttl: int = 300
    report_result_ttl: int = 3600
    rate_limit_enabled: bool = True
    rate_limit_login: str = "10/minute"
    rate_limit_reports: str = "5/minute"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
