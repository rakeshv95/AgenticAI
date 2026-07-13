"""
chainlit_app.py — eComBot Generative UI (Day 10)
=================================================
Run:
    chainlit run src/ui/chainlit_app.py -w

Features (Day 10+):
  - Structured order cards and product cards via cl.Text elements
  - Expandable Steps for every tool call
  - Action buttons (e.g. Confirm cancel, View more products)
  - Persistent session state (destination, last order) across turns
  - Agent routing indicator (which agent handled the query)
  - Reasoning panel for Sales Agent (Day 12)
  - Guardrail blocked indicator (Day 13)

Requires:
    pip install chainlit
"""

import json
import os
import pathlib
import sys
import uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from dotenv import load_dotenv
load_dotenv()

import chainlit as cl
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from src.config.settings import settings
from src.config.routing import classify_query
from src.agents.reasoning import run_turn, TurnResult

APP_NAME = settings.app_name

# ── ADK helpers ────────────────────────────────────────────────────────────

def _build_msg(text: str) -> types.Content:
    return types.Content(role="user", parts=[types.Part(text=text)])


async def _simple_ask(runner: Runner, user_id: str, session_id: str, text: str) -> str:
    """Plain ask without reasoning narration."""
    reply = ""
    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=_build_msg(text),
    ):
        if event.is_final_response() and event.content and event.content.parts:
            reply = event.content.parts[0].text or ""
    return reply.strip()


# ── Session lifecycle ──────────────────────────────────────────────────────

@cl.on_chat_start
async def on_start():
    """Initialise a fresh ADK session for this Chainlit user."""
    from src.agents.orchestrator import orchestrator

    svc = InMemorySessionService()
    user_id = f"ui-{uuid.uuid4().hex[:6]}"
    session_id = f"chat-{uuid.uuid4().hex[:8]}"
    runner = Runner(agent=orchestrator, app_name=APP_NAME, session_service=svc)
    await svc.create_session(app_name=APP_NAME, user_id=user_id, session_id=session_id)

    cl.user_session.set("runner", runner)
    cl.user_session.set("user_id", user_id)
    cl.user_session.set("session_id", session_id)
    cl.user_session.set("turn_index", 0)

    await cl.Message(
        content=(
            "👋 Hi! I'm **eComBot** — your TechZone electronics assistant.\n\n"
            "I can help with **order tracking**, **cancellations**, **product info**, "
            "and **recommendations**. What can I do for you today?"
        )
    ).send()


# ── Message handler ────────────────────────────────────────────────────────

@cl.on_message
async def on_message(message: cl.Message):
    runner: Runner = cl.user_session.get("runner")
    user_id: str = cl.user_session.get("user_id")
    session_id: str = cl.user_session.get("session_id")
    turn_index: int = cl.user_session.get("turn_index", 0)

    user_text = message.content.strip()

    # ── Route classification indicator ────────────────────────────────────
    route = classify_query(user_text)

    # ── Run the turn with reasoning narration ─────────────────────────────
    async with cl.Step(name=f"🤖 eComBot ({route})", show_input=False) as step:
        turn_result: TurnResult = await run_turn(
            runner, user_id, session_id, user_text, turn_index
        )

        # Show tool calls as child steps
        for rs in turn_result.steps:
            if rs.kind in ("action", "observation"):
                emoji = "🔧" if rs.kind == "action" else "📋"
                async with cl.Step(name=f"{emoji} {rs.label}", show_input=False) as tool_step:
                    tool_step.output = rs.detail or "(no detail)"

        step.output = f"Route: {route} | Tools called: {turn_result.tool_call_count}"

    cl.user_session.set("turn_index", turn_index + 1)

    # ── Check for guardrail events ────────────────────────────────────────
    # (Session state is in the ADK Runner — extract from final text heuristic)
    final_text = turn_result.final_text or "[No response]"
    elements: list[cl.Element] = []

    if "⛔" in final_text:
        # Guardrail fired — show a warning badge
        elements.append(
            cl.Text(
                name="🛡 Guardrail intercepted",
                content="This request was blocked by an eComBot safety guardrail.",
                display="inline",
            )
        )

    # ── Render structured cards for orders ────────────────────────────────
    if any(kw in final_text.lower() for kw in ("shipped", "processing", "confirmed", "delivered", "cancelled")):
        if "ORD-" in final_text.upper():
            elements.append(
                cl.Text(
                    name="📦 Order Info",
                    content=final_text,
                    display="side",
                )
            )

    # ── Reasoning panel (Sales Agent — Day 12) ────────────────────────────
    if turn_result.tool_call_count > 0 and route == "deep-support":
        reasoning_lines = []
        for i, rs in enumerate(turn_result.steps, 1):
            reasoning_lines.append(f"{i}. [{rs.kind.upper()}] {rs.label}")
            if rs.detail:
                reasoning_lines.append(f"   → {rs.detail[:120]}")
        if reasoning_lines:
            elements.append(
                cl.Text(
                    name="🧠 Agent Reasoning",
                    content="\n".join(reasoning_lines),
                    display="side",
                )
            )

    # ── Send final response ───────────────────────────────────────────────
    await cl.Message(content=final_text, elements=elements).send()


# ── Action handlers (cancel confirmation) ─────────────────────────────────

@cl.action_callback("confirm_cancel")
async def on_confirm_cancel(action: cl.Action):
    runner: Runner = cl.user_session.get("runner")
    user_id: str = cl.user_session.get("user_id")
    session_id: str = cl.user_session.get("session_id")

    order_id = action.value or ""
    confirm_text = f"Yes, please cancel my order {order_id}. I confirm the cancellation."
    reply = await _simple_ask(runner, user_id, session_id, confirm_text)
    await cl.Message(content=reply).send()
    await action.remove()
