"""
session_service.py — Session backend selector for eComBot (Day 04)
--------------------------------------------------------------------
Selects the ADK session service based on SESSION_BACKEND env var:

    SESSION_BACKEND=memory    — InMemorySessionService  (default, Day 01-03)
    SESSION_BACKEND=redis     — RedisSessionService      (needs Redis)
    SESSION_BACKEND=database  — DatabaseSessionService   (needs PostgreSQL, asyncpg)

Example:
    SESSION_BACKEND=database python demo.py

Evolution:
    Day 01-03 → memory (no infrastructure)
    Day 04+   → database (full PostgreSQL persistence) or redis
"""

import logging
import os
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from google.adk.sessions import InMemorySessionService

log = logging.getLogger(__name__)


def get_session_service():
    """
    Return the active ADK session service based on SESSION_BACKEND env var.

    Falls back gracefully to InMemorySessionService if the required
    infrastructure package is not installed or the service cannot connect.
    """
    backend = os.getenv("SESSION_BACKEND", "memory").lower()

    if backend == "memory":
        log.info("Session backend: InMemory (no persistence)")
        return InMemorySessionService()

    if backend == "redis":
        try:
            from adk_extra_services.sessions import RedisSessionService  # type: ignore
            from src.config.settings import settings
            svc = RedisSessionService(redis_url=settings.redis_url)
            log.info(
                "Session backend: Redis (%s:%s)",
                settings.redis_host, settings.redis_port,
            )
            return svc
        except ImportError:
            log.warning(
                "adk-extra-services not installed; falling back to InMemory. "
                "Run:  pip install adk-extra-services"
            )
            return InMemorySessionService()
        except Exception as exc:
            log.warning("Redis session init failed (%s); using InMemory.", exc)
            return InMemorySessionService()

    if backend == "database":
        try:
            from google.adk.sessions import DatabaseSessionService
            from src.config.settings import settings
            svc = DatabaseSessionService(db_url=settings.adk_db_url)
            log.info(
                "Session backend: PostgreSQL (%s:%s/%s)",
                settings.pg_host, settings.pg_port, settings.pg_db,
            )
            return svc
        except Exception as exc:
            log.warning(
                "PostgreSQL session init failed (%s); using InMemory.", exc
            )
            return InMemorySessionService()

    log.warning("Unknown SESSION_BACKEND=%r; using InMemory.", backend)
    return InMemorySessionService()
