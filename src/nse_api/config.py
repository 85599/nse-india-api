"""Configuration management via environment variables or .env file."""

from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


class NSESettings(BaseSettings):
    """Runtime settings for the NSE India API server and client."""

    model_config = SettingsConfigDict(
        env_prefix="NSE_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    base_url: str = "https://www.nseindia.in"
    rate_limit_interval: float = 20.0
    cache_ttl: float = 20.0
    static_cache_ttl: float = 3600.0
    queue_requests: bool = True
    request_timeout: float = 15.0
    max_retries: int = 2
    api_key: str = ""
    host: str = "0.0.0.0"
    port: int = 8000
    cors_origins: str = "*"

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a list."""
        origins = [item.strip() for item in self.cors_origins.split(",") if item.strip()]
        return origins or ["*"]
