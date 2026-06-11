"""Application configuration loaded from environment variables / .env file.

A single ``DATABASE_URL`` abstraction lets the same code run against SQLite
locally and PostgreSQL in production (see README).
"""
from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

# backend/ directory (parent of app/)
BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "RegLoop AI"
    environment: str = "local"

    # Database. SQLite by default for local dev; set a postgresql:// URL for prod.
    database_url: str = f"sqlite:///{BASE_DIR / 'regloop.db'}"

    # Where uploaded source documents are stored on disk.
    storage_dir: str = str(BASE_DIR / "storage")

    # LLM configuration. provider = "anthropic" | "demo".
    # When provider is "anthropic" but no API key is present, the app falls back
    # to the clearly-labeled deterministic "demo" analysis mode so the full
    # workflow still runs offline.
    llm_provider: str = "anthropic"
    anthropic_api_key: str | None = None
    # Default to the most capable model; override with LLM_MODEL (e.g.
    # claude-sonnet-4-6 to reduce cost). Note: Opus 4.8 rejects temperature/
    # top_p/budget_tokens, so the client sends none of them.
    llm_model: str = "claude-opus-4-8"
    llm_max_tokens: int = 12000

    # FR-3 (forum-confirmed 2026-06-11): policy matches with confidence below
    # this threshold are excluded from mapping results (primary and alternates).
    # Override with MIN_MAPPING_CONFIDENCE.
    min_mapping_confidence: float = 0.3

    # Comma-separated list of allowed CORS origins for the Next.js frontend.
    cors_origins: str = "http://localhost:3000,http://127.0.0.1:3000"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def storage_path(self) -> Path:
        p = Path(self.storage_dir)
        p.mkdir(parents=True, exist_ok=True)
        return p


@lru_cache
def get_settings() -> Settings:
    return Settings()
