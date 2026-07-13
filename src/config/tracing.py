"""
tracing.py — LangSmith trace export for eComBot (Day 12)
=========================================================
Sends each completed turn to LangSmith as a root run with one child run
per ReasoningStep (action/observation/reflection/exit).

No-op if LANGSMITH_API_KEY is not set — every other feature works the same
with or without LangSmith configured.

Usage:
    from src.config.tracing import trace_turn
    run_id = await trace_turn("sales_agent", uid, sid, msg, turn_result, idx)
"""

import datetime
import json
import os
import uuid

_client = None
_checked = False


def _get_client():
    global _client, _checked
    if _checked:
        return _client
    _checked = True
    if not os.environ.get("LANGSMITH_API_KEY"):
        return None
    try:
        from langsmith import Client  # type: ignore
        _client = Client()
    except ImportError:
        _client = None
    return _client


_RUN_TYPE_BY_KIND = {
    "action": "tool",
    "observation": "tool",
    "reflection": "chain",
    "exit": "chain",
}


def trace_turn(
    agent_name: str,
    user_id: str,
    session_id: str,
    message: str,
    turn_result,
    turn_index: int,
) -> str | None:
    """
    Export a completed turn to LangSmith. Returns the root run ID, or None.

    Args:
        agent_name:  Name of the agent (e.g. "ecombot_sales").
        user_id:     Session user identifier.
        session_id:  Session identifier.
        message:     The user's input message.
        turn_result: TurnResult dataclass from reasoning.run_turn().
        turn_index:  0-based turn number within the session.
    """
    client = _get_client()
    if client is None:
        return None

    project = os.environ.get("LANGSMITH_PROJECT", "ecombot")
    root_id = str(uuid.uuid4())
    now = datetime.datetime.now(datetime.timezone.utc)

    try:
        client.create_run(
            id=root_id,
            name=f"{agent_name} — turn {turn_index}",
            run_type="chain",
            inputs={"message": message},
            project_name=project,
            start_time=now,
            extra={
                "metadata": {
                    "user_id": user_id,
                    "session_id": session_id,
                    "is_reflection": turn_result.is_reflection,
                    "tool_call_count": turn_result.tool_call_count,
                    "exit_reason": turn_result.exit_reason,
                }
            },
        )
        for step in turn_result.steps:
            child_id = str(uuid.uuid4())
            client.create_run(
                id=child_id,
                parent_run_id=root_id,
                name=f"{step.kind}: {step.label}",
                run_type=_RUN_TYPE_BY_KIND.get(step.kind, "chain"),
                inputs={"detail": step.detail},
                project_name=project,
                start_time=now,
            )
            client.update_run(
                child_id,
                outputs={"result": step.detail},
                end_time=datetime.datetime.now(datetime.timezone.utc),
            )
        client.update_run(
            root_id,
            outputs={"response": turn_result.final_text},
            end_time=datetime.datetime.now(datetime.timezone.utc),
        )
    except Exception as exc:
        import logging
        logging.getLogger(__name__).debug("LangSmith trace failed: %s", exc)
        return None

    return root_id
