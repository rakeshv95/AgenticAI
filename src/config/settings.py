"""
settings.py — Centralized configuration for eComBot
------------------------------------------------------
All service credentials are read from environment variables only.
No secrets are hardcoded here.

Usage:
    from src.config.settings import settings
    conn = psycopg2.connect(dsn=settings.pg_dsn)
"""

import os
from dataclasses import dataclass, field

from dotenv import load_dotenv

load_dotenv()


@dataclass
class Settings:
    # ── Application ────────────────────────────────────────────────────────
    app_name: str = "ecombot"

    # ── LLM model routing (Day 07) ─────────────────────────────────────────
    # fast-faq: lightweight model — order status, simple product queries
    fast_model: str = field(
        default_factory=lambda: os.getenv(
            "FAST_MODEL", "openrouter/google/gemini-2.5-flash"
        )
    )
    # deep-support: stronger model — complaints, comparisons, multi-step flows
    deep_model: str = field(
        default_factory=lambda: os.getenv(
            "DEEP_MODEL", "openrouter/google/gemini-2.5-pro"
        )
    )
    # cross-provider fallback (OpenAI via OpenRouter)
    backup_model: str = field(
        default_factory=lambda: os.getenv(
            "BACKUP_MODEL", "openrouter/openai/gpt-4o-mini"
        )
    )

    # ── PostgreSQL (Day 04+) ───────────────────────────────────────────────
    pg_host: str = field(default_factory=lambda: os.getenv("PG_HOST", "localhost"))
    pg_port: int = field(default_factory=lambda: int(os.getenv("PG_PORT", "5432")))
    pg_db: str = field(default_factory=lambda: os.getenv("PG_DB", "ecombot"))
    pg_user: str = field(default_factory=lambda: os.getenv("PG_USER", "ecombot"))
    pg_password: str = field(default_factory=lambda: os.getenv("PG_PASSWORD", ""))

    # ── Redis (Day 04+) ────────────────────────────────────────────────────
    redis_host: str = field(default_factory=lambda: os.getenv("REDIS_HOST", "localhost"))
    redis_port: int = field(default_factory=lambda: int(os.getenv("REDIS_PORT", "6379")))
    redis_password: str = field(default_factory=lambda: os.getenv("REDIS_PASSWORD", ""))
    redis_session_ttl: int = field(
        default_factory=lambda: int(os.getenv("REDIS_SESSION_TTL", "3600"))
    )

    # ── RAG (Day 05-06) ────────────────────────────────────────────────────
    chroma_persist_dir: str = field(
        default_factory=lambda: os.getenv("CHROMA_PERSIST_DIR", ".chroma_store")
    )
    embedding_model: str = field(
        default_factory=lambda: os.getenv(
            "EMBEDDING_MODEL", "openrouter/openai/text-embedding-3-small"
        )
    )
    rag_collection: str = "ecombot_kb"
    rag_top_k: int = 3

    # ── Derived connection strings ─────────────────────────────────────────

    @property
    def redis_url(self) -> str:
        """Redis URL for RedisSessionService."""
        if self.redis_password:
            return f"redis://:{self.redis_password}@{self.redis_host}:{self.redis_port}"
        return f"redis://{self.redis_host}:{self.redis_port}"

    @property
    def pg_dsn(self) -> str:
        """psycopg2-compatible DSN for the sync connection pool."""
        return (
            f"host={self.pg_host} port={self.pg_port} "
            f"dbname={self.pg_db} user={self.pg_user} "
            f"password={self.pg_password}"
        )

    @property
    def adk_db_url(self) -> str:
        """
        SQLAlchemy URL for ADK DatabaseSessionService.
        Must use asyncpg — ADK requires an async driver.
        psycopg2 is used only by db.py's sync ThreadedConnectionPool.
        """
        return (
            f"postgresql+asyncpg://{self.pg_user}:{self.pg_password}"
            f"@{self.pg_host}:{self.pg_port}/{self.pg_db}"
        )


# Module-level singleton — import this everywhere.
settings = Settings()

# Backwards-compat aliases (used by Day 01-03 code)
APP_NAME = settings.app_name
MODEL = settings.fast_model
