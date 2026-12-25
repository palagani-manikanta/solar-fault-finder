from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Read from environment variables, so no secret lives in the code."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    secure_cookies: bool = True
    session_days: int = 14
    max_upload_bytes: int = 10 * 1024 * 1024
    worker_poll_seconds: float = 2.0
    # Judge uploads inside the API instead of in a separate program. Nothing runs while nobody
    # uses the site, so a host can put it to sleep.
    worker_in_api: bool = False

    @field_validator("database_url")
    @classmethod
    def use_psycopg(cls, url: str) -> str:
        """Hosts hand out plain postgresql:// addresses, which need the driver's name added."""
        scheme, separator, rest = url.partition("://")
        return f"postgresql+psycopg://{rest}" if separator and scheme in ("postgres", "postgresql") else url


@lru_cache
def get_settings() -> Settings:
    return Settings()
