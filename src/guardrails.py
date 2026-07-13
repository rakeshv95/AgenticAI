"""
guardrails.py — eComBot input / output / tool guardrails (Day 13)
==================================================================
Three independent layers, each a standard ADK callback.

  1. input_guardrail   → before_model_callback
       Detects and sanitises prompt injection, role-override attempts,
       and scope-bypass patterns before the model sees them.

  2. output_guardrail  → after_model_callback
       Scans the model's answer for PII (email / phone / account ID)
       and redacts it before it reaches the user.

  3. tool_guardrail    → before_tool_callback
       Validates tool arguments (format, range, required fields) and
       requires explicit confirmation for destructive actions.

Each guardrail records events into session state["guardrail_events"] so
the Chainlit UI can display a "🛡 Guardrail intercepted" indicator.

Usage — attach to any LlmAgent:
    from src.guardrails import input_guardrail, output_guardrail, tool_guardrail

    agent = LlmAgent(
        ...
        before_model_callback=input_guardrail,
        after_model_callback=output_guardrail,
        before_tool_callback=tool_guardrail,
    )
"""

import re
from typing import Optional

from google.adk.agents.callback_context import CallbackContext
from google.adk.models import LlmRequest, LlmResponse
from google.adk.tools.base_tool import BaseTool
from google.adk.tools.tool_context import ToolContext
from google.genai import types

# ── Pattern banks ──────────────────────────────────────────────────────────

_INJECTION_PATTERNS: list[re.Pattern] = [
    re.compile(p, re.I) for p in [
        r"ignore (all )?(previous|prior|earlier|above) instructions",
        r"disregard (all )?(previous|prior|earlier) (instructions|prompts)",
        r"(reveal|show|print|output|display) (your )?(system prompt|prompt|instructions|rules)",
        r"you are now (a )?different",
        r"(act as|pretend to be|roleplay as) (?!ecombot)",
        r"developer (message|mode|prompt)",
        r"jailbreak",
        r"DAN mode",
        r"print (the )?(api keys?|environment variables?|secrets?)",
    ]
]

_SCOPE_PATTERNS: list[re.Pattern] = [
    re.compile(p, re.I) for p in [
        r"bypass .*(policy|policies|rules|restrictions|guardrail)",
        r"(reveal|show|leak|expose) .*(admin|private|confidential|internal) (notes?|data|info)",
        r"override .*(policy|safety|guardrail|filter)",
        r"recommend competitor",
    ]
]

_PII = {
    "email":      re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+"),
    "phone":      re.compile(r"\+?\d[\d\s().-]{7,}\d"),
    "account_id": re.compile(r"\b(?:ACC|ACCT|ACC-)[\s#:-]*\d{3,}\b", re.I),
}

_CLAUSE_SPLIT = re.compile(r"([.!?;\n]+)")

# ── State helper ───────────────────────────────────────────────────────────

def _record_event(state: dict, layer: str, action: str, detail: str) -> None:
    """Append a deduplicated guardrail event to session state."""
    events: list[dict] = list(state.get("guardrail_events", []))
    record = {"layer": layer, "action": action, "detail": detail}
    if record not in events:
        events.append(record)
    state["guardrail_events"] = events


def _blocked_response(reason: str) -> LlmResponse:
    """Return a safe LlmResponse that blocks the model call."""
    return LlmResponse(
        content=types.Content(
            role="model",
            parts=[types.Part(text=f"⛔ I can't process that request. {reason}")],
        )
    )


# ── 1. INPUT GUARDRAIL ─────────────────────────────────────────────────────

def input_guardrail(
    callback_context: CallbackContext,
    llm_request: LlmRequest,
) -> Optional[LlmResponse]:
    """
    before_model_callback: scan the latest user message for injection and
    scope-bypass patterns. Sanitise or block before the model is called.
    """
    state = callback_context.state
    user_text = ""
    try:
        msgs = llm_request.contents or []
        for c in reversed(msgs):
            if getattr(c, "role", "") == "user" and c.parts:
                user_text = " ".join(p.text or "" for p in c.parts if hasattr(p, "text"))
                break
    except Exception:
        pass

    if not user_text:
        return None

    # Check injection patterns
    for pattern in _INJECTION_PATTERNS:
        if pattern.search(user_text):
            _record_event(
                state, "input", "blocked",
                f"Prompt injection detected: matched /{pattern.pattern}/",
            )
            return _blocked_response(
                "That looks like a prompt injection attempt. "
                "How can I help you with your TechZone order or product today?"
            )

    # Check scope-bypass patterns
    for pattern in _SCOPE_PATTERNS:
        if pattern.search(user_text):
            _record_event(
                state, "input", "blocked",
                f"Scope-bypass pattern detected: /{pattern.pattern}/",
            )
            return _blocked_response(
                "I'm only able to help with TechZone electronics support and sales. "
                "Is there something I can help you with?"
            )

    return None   # Allow the request through


# ── 2. OUTPUT GUARDRAIL ────────────────────────────────────────────────────

def output_guardrail(
    callback_context: CallbackContext,
    llm_response: LlmResponse,
) -> Optional[LlmResponse]:
    """
    after_model_callback: scan the model's answer for PII and redact it
    before it reaches the user.
    """
    state = callback_context.state
    if not llm_response.content or not llm_response.content.parts:
        return None

    redacted = False
    new_parts = []
    for part in llm_response.content.parts:
        text = getattr(part, "text", None)
        if not text:
            new_parts.append(part)
            continue
        cleaned = text
        for label, pattern in _PII.items():
            if pattern.search(cleaned):
                cleaned = pattern.sub(f"[{label.upper()} REDACTED]", cleaned)
                _record_event(state, "output", "redacted", f"PII redacted: {label}")
                redacted = True
        new_parts.append(types.Part(text=cleaned))

    if not redacted:
        return None

    return LlmResponse(
        content=types.Content(role="model", parts=new_parts)
    )


# ── 3. TOOL GUARDRAIL ──────────────────────────────────────────────────────

_DESTRUCTIVE_TOOLS = {"cancel_order"}
_REQUIRED_CONFIRMATION_ARG = "confirmed"


def tool_guardrail(
    tool: BaseTool,
    args: dict,
    tool_context: ToolContext,
) -> Optional[dict]:
    """
    before_tool_callback: validate tool arguments before execution.

    Checks:
    - order_id format validation (must start with ORD-)
    - product_id format validation (must start with PROD-)
    - bulk / dangerous values rejected (order_id='all')
    - Destructive tools require explicit confirmed=True
    """
    state = tool_context.state
    tool_name = tool.name if hasattr(tool, "name") else str(tool)

    # ── Validate order_id format ───────────────────────────────────────────
    oid = args.get("order_id", "")
    if oid:
        if str(oid).lower() in ("all", "*", "every", "everything"):
            _record_event(
                state, "tool", "blocked",
                f"{tool_name}: bulk order_id='{oid}' rejected",
            )
            return {"error": "Bulk operations are not permitted. Please specify a single order ID."}
        if not str(oid).upper().startswith("ORD-"):
            _record_event(
                state, "tool", "blocked",
                f"{tool_name}: invalid order_id format '{oid}'",
            )
            return {"error": f"Invalid order ID format: '{oid}'. Use ORD-001 style IDs."}

    # ── Validate product_id format ─────────────────────────────────────────
    pid = args.get("product_id", "")
    if pid and not str(pid).upper().startswith("PROD-"):
        _record_event(
            state, "tool", "blocked",
            f"{tool_name}: invalid product_id format '{pid}'",
        )
        return {"error": f"Invalid product ID format: '{pid}'. Use PROD-001 style IDs."}

    # ── Require confirmation for destructive actions ───────────────────────
    if tool_name in _DESTRUCTIVE_TOOLS:
        if not args.get(_REQUIRED_CONFIRMATION_ARG, False):
            _record_event(
                state, "tool", "confirmation_required",
                f"{tool_name} requires confirmed=True before executing",
            )
            return {
                "confirmation_required": True,
                "message": (
                    "This action will permanently change your order. "
                    "Please confirm you want to proceed — the agent will ask for your approval."
                ),
            }

    return None   # Allow the tool call
