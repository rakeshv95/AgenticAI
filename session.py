"""
session.py — Runner + session factory for eComBot
--------------------------------------------------
demo.py calls make_runner(agent) to get a Runner + isolated session.
ADK Web creates its own session internally — this file is not used by it.

Backend is selected by SESSION_BACKEND env var (see src/services/session_service.py):
    memory   (default) — no infrastructure needed
    redis    — sessions in Redis (needs REDIS_* vars + Docker)
    database — sessions in PostgreSQL (needs PG_* vars + Docker)
"""

import uuid
import pathlib
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from google.adk.runners import Runner

from src.config.settings import settings
from src.services.session_service import get_session_service


async def make_runner(agent) -> tuple[Runner, str, str]:
    """
    Wrap an agent in a Runner with a fresh isolated session.
    Returns (runner, user_id, session_id).
    """
    session_service = get_session_service()
    runner = Runner(
        agent=agent,
        app_name=settings.app_name,
        session_service=session_service,
    )
    user_id = f"user-{uuid.uuid4().hex[:6]}"
    session_id = f"session-{uuid.uuid4().hex[:8]}"
    await session_service.create_session(
        app_name=settings.app_name,
        user_id=user_id,
        session_id=session_id,
    )
    return runner, user_id, session_id

