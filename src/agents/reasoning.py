"""
reasoning.py — ReAct reasoning loop narration for eComBot (Day 12)
====================================================================
The ADK Runner already executes the ReAct loop (feed tool results back
to the model until it stops calling tools). This module narrates it:
every function_call/function_response pair becomes an Action/Observation
step, a constraint-revision turn becomes a Reflection step, and the
reason the loop stopped becomes an Exit step.

Used by the Sales Agent and the Chainlit UI to show a "reasoning panel".

Public API:
    run_turn(runner, user_id, session_id, message, turn_index) → TurnResult
"""

import json
from dataclasses import dataclass, field

from google.genai import types

_REFLECTION_MARKERS = (
    "too expensive", "too pricey", "over budget", "i said under",
    "actually", "instead", "i meant", "rather have",
    "not what i wanted", "change my mind",
)


@dataclass
class ReasoningStep:
    kind: str    # "action" | "observation" | "reflection" | "exit"
    label: str
    detail: str = ""


@dataclass
class TurnResult:
    final_text: str = ""
    final_author: str = ""
    steps: list[ReasoningStep] = field(default_factory=list)
    exit_reason: str = ""
    tool_call_count: int = 0
    is_reflection: bool = False


def _looks_like_reflection(message: str) -> bool:
    low = message.lower()
    return any(m in low for m in _REFLECTION_MARKERS)


async def run_turn(
    runner,
    user_id: str,
    session_id: str,
    message: str,
    turn_index: int,
) -> TurnResult:
    """
    Run one user turn and narrate the reasoning loop as structured steps.

    Args:
        runner:      ADK Runner wrapping the agent.
        user_id:     Session user identifier.
        session_id:  Session identifier.
        message:     The user's message text.
        turn_index:  0 for the first turn; 1+ for follow-ups.
                     Reflection is only detected on follow-up turns.

    Returns:
        TurnResult with the final text, reasoning steps, and metadata.
    """
    result = TurnResult()

    if turn_index > 0 and _looks_like_reflection(message):
        result.is_reflection = True
        result.steps.append(
            ReasoningStep(
                kind="reflection",
                label="Constraint revised",
                detail=f'Customer adjusted constraint: "{message}"',
            )
        )

    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=types.Content(role="user", parts=[types.Part(text=message)]),
    ):
        if not event.content or not event.content.parts:
            continue

        for part in event.content.parts:
            # Tool call (Action)
            if fc := getattr(part, "function_call", None):
                result.tool_call_count += 1
                args = dict(fc.args or {})
                result.steps.append(
                    ReasoningStep(
                        kind="action",
                        label=f"Tool call: {fc.name}",
                        detail=json.dumps(args, ensure_ascii=False),
                    )
                )
            # Tool response (Observation)
            elif fr := getattr(part, "function_response", None):
                resp = fr.response or {}
                summary = json.dumps(resp, ensure_ascii=False)[:200]
                result.steps.append(
                    ReasoningStep(
                        kind="observation",
                        label=f"Tool result: {fr.name}",
                        detail=summary,
                    )
                )
            # Final text answer
            elif text := getattr(part, "text", None):
                if text.strip():
                    result.final_text = text.strip()
                    result.final_author = getattr(event.content, "role", "model")

        if event.is_final_response():
            if result.tool_call_count > 0:
                exit_reason = f"Completed after {result.tool_call_count} tool call(s)"
            elif result.is_reflection:
                exit_reason = "Reflected and produced adjusted recommendation"
            else:
                exit_reason = "Answered directly"
            result.exit_reason = exit_reason
            result.steps.append(
                ReasoningStep(kind="exit", label="Response ready", detail=exit_reason)
            )

    return result
