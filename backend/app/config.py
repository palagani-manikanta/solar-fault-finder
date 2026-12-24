from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables, so no secret lives in the code."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    secure_cookies: bool = True
    session_days: int = 14
    max_upload_bytes: int = 10 * 1024 * 1024
    worker_poll_seconds: float = 2.0


@lru_cache
def get_settings() -> Settings:
    return Settings()
