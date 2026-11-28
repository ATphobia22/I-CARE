"""iCARE API configuration. Fail fast on invalid env; never a default secret."""

from __future__ import annotations

from typing import Annotated

from pydantic import field_validator
from pydantic_settings import BaseSettings, NoDecode, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    database_url: str = "sqlite:///./icare.db"
    admin_token: str | None = None
    cors_origins: Annotated[list[str], NoDecode] = ["http://localhost:8000", "http://127.0.0.1:8000"]
    nws_user_agent: str = "iCARE/0.1.0 (contact: admin@example.invalid)"
    live_cache_ttl_seconds: int = 600

    @field_validator("database_url")
    @classmethod
    def _validate_database_url(cls, v: str) -> str:
        if not (
            v.startswith("sqlite:///")
            or v.startswith("postgresql://")
            or v.startswith("postgresql+psycopg2://")
        ):
            raise ValueError(
                f"DATABASE_URL must start with sqlite:/// or postgresql:// (got {v[:32]!r}...)"
            )
        return v

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_cors_origins(cls, v: object) -> object:
        if isinstance(v, str):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @field_validator("cors_origins")
    @classmethod
    def _validate_cors_origins(cls, v: list[str]) -> list[str]:
        for origin in v:
            if not (origin.startswith("http://") or origin.startswith("https://")):
                raise ValueError(f"CORS_ORIGINS entry must be an http(s) origin (got {origin!r})")
        if not v:
            raise ValueError("CORS_ORIGINS must contain at least one origin")
        return v

    @field_validator("live_cache_ttl_seconds")
    @classmethod
    def _validate_ttl(cls, v: int) -> int:
        if v <= 0:
            raise ValueError("LIVE_CACHE_TTL_SECONDS must be > 0")
        return v


settings = Settings()
