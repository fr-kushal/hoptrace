"""
HopTrace Backend Configuration
Environment variables and application settings via pydantic-settings.
All values sourced from environment variables / .env file.
"""

from __future__ import annotations

import secrets
from functools import lru_cache
from typing import Literal

from pydantic import AnyHttpUrl, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ───────────────────────────────────────────────────────────
    APP_ENV: Literal["development", "staging", "production"] = "development"
    APP_NAME: str = "HopTrace"
    APP_VERSION: str = "1.0.0"
    SECRET_KEY: str = secrets.token_urlsafe(32)
    DEBUG: bool = True
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"] = "INFO"

    # ── LLM Provider ──────────────────────────────────────────────────────────
    LLM_PROVIDER: Literal["mock", "openai", "claude", "gemini", "ollama"] = "mock"
    LLM_MAX_TOKENS: int = 4096
    LLM_TEMPERATURE: float = 0.1
    LLM_TIMEOUT: int = 120

    # ── OpenAI ────────────────────────────────────────────────────────────────
    OPENAI_API_KEY: str = ""
    OPENAI_MODEL: str = "gpt-4o"
    OPENAI_BASE_URL: str = "https://api.openai.com/v1"

    # ── Anthropic ─────────────────────────────────────────────────────────────
    ANTHROPIC_API_KEY: str = ""
    CLAUDE_MODEL: str = "claude-3-5-sonnet-20241022"

    # ── Gemini ────────────────────────────────────────────────────────────────
    GOOGLE_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-1.5-pro"

    # ── Ollama ────────────────────────────────────────────────────────────────
    OLLAMA_BASE_URL: str = "http://localhost:11434"
    OLLAMA_MODEL: str = "llama3.2"

    # ── PostgreSQL ────────────────────────────────────────────────────────────
    POSTGRES_HOST: str = "localhost"
    POSTGRES_PORT: int = 5432
    POSTGRES_DB: str = "hoptrace"
    POSTGRES_USER: str = "hoptrace"
    POSTGRES_PASSWORD: str = "hoptrace_secret"
    DATABASE_URL: str = "postgresql+asyncpg://hoptrace:hoptrace_secret@localhost:5432/hoptrace"
    SYNC_DATABASE_URL: str = "postgresql://hoptrace:hoptrace_secret@localhost:5432/hoptrace"

    # ── Redis ─────────────────────────────────────────────────────────────────
    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_PASSWORD: str = ""
    REDIS_DB: int = 0
    REDIS_URL: str = "redis://localhost:6379/0"

    # ── Celery ────────────────────────────────────────────────────────────────
    CELERY_BROKER_URL: str = "redis://localhost:6379/1"
    CELERY_RESULT_BACKEND: str = "redis://localhost:6379/2"

    # ── Backend ───────────────────────────────────────────────────────────────
    BACKEND_HOST: str = "0.0.0.0"
    BACKEND_PORT: int = 8000
    BACKEND_WORKERS: int = 4
    CORS_ORIGINS: list[str] = ["http://localhost:3000", "http://localhost:3001"]

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors(cls, v: Any) -> list[str]:
        if isinstance(v, str):
            v_str = v.strip()
            if v_str.startswith("[") and v_str.endswith("]"):
                import json
                try:
                    return json.loads(v_str)
                except Exception:
                    pass
            return [origin.strip() for origin in v_str.split(",") if origin.strip()]
        return v

    # ── JWT ───────────────────────────────────────────────────────────────────
    JWT_SECRET: str = secrets.token_urlsafe(32)
    JWT_ALGORITHM: str = "HS256"
    JWT_EXPIRE_MINUTES: int = 1440

    # ── Datasets ──────────────────────────────────────────────────────────────
    DATASETS_DIR: str = "./datasets/cache"
    HF_DATASETS_CACHE: str = "./datasets/cache/huggingface"
    DATASET_MAX_SAMPLES: int = 500

    # ── Experiments ───────────────────────────────────────────────────────────
    EXPERIMENTS_DIR: str = "./experiments/results"
    REPORTS_DIR: str = "./experiments/reports"
    MAX_CONCURRENT_EXPERIMENTS: int = 4

    # ── Storage ───────────────────────────────────────────────────────────────
    UPLOADS_DIR: str = "./storage/uploads"
    EXPORTS_DIR: str = "./storage/exports"

    # ── Monitoring ────────────────────────────────────────────────────────────
    ENABLE_METRICS: bool = True
    METRICS_PORT: int = 9090

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    @property
    def is_development(self) -> bool:
        return self.APP_ENV == "development"


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings singleton."""
    return Settings()


# Module-level alias for convenience
settings = get_settings()
