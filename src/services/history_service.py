"""
history_service.py — Durable conversation history in PostgreSQL (Day 04)
--------------------------------------------------------------------------
Every conversation turn is written here after each exchange.
This is separate from ADK's own session tables — it captures a clean,
human-readable audit trail: who said what, when, and which tools were called.

Boundary:
  Session state  = short-lived working memory (Redis / ADK session)
  History        = durable, append-only record of every turn (PostgreSQL)

If PostgreSQL is unavailable, writes are silently skipped (non-fatal).

Public API:
    record_turn(session_id, user_id, role, content, tool_calls)
    get_history(session_id) → list[dict]
"""

import json
import logging
import sys
import pathlib
from typing import Any

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

log = logging.getLogger(__name__)


def record_turn(
    session_id: str,
    user_id: str,
    role: str,
    content: str,
    tool_calls: list[dict[str, Any]] | None = None,
) -> None:
    """
    Append one conversation turn to session_history.

    Args:
        session_id:  ADK session identifier.
        user_id:     User identifier.
        role:        'user' or 'model'.
        content:     The text content of the turn.
        tool_calls:  Optional list of tool call records ({name, args}).
    """
    try:
        from src.services.db import execute
        execute(
            """
            INSERT INTO session_history (session_id, user_id, role, content, tool_calls)
            VALUES (%s, %s, %s, %s, %s)
            """,
            (
                session_id,
                user_id,
                role,
                content,
                json.dumps(tool_calls) if tool_calls else None,
            ),
        )
    except Exception as exc:
        # History write failures are non-fatal — log and continue.
        log.debug("History write skipped (DB unavailable): %s", exc)


def get_history(session_id: str) -> list[dict[str, Any]]:
    """
    Retrieve all turns for a session in chronological order.

    Returns an empty list if PostgreSQL is unavailable.
    """
    try:
        from src.services.db import query_all
        return query_all(
            """
            SELECT session_id, user_id, role, content, tool_calls, created_at
            FROM session_history
            WHERE session_id = %s
            ORDER BY created_at ASC
            """,
            (session_id,),
        )
    except Exception as exc:
        log.debug("History read skipped (DB unavailable): %s", exc)
        return []
