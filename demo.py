"""
demo.py — eComBot interactive demo (Day 01 → Day 07)
=====================================================
Google ADK · LiteLLM · OpenRouter · Session persistence

Runs a single persistent session — state accumulates across all turns.
Type any prompt freely or follow the scenario guide printed at startup.
Type  q  or  quit  to exit.

Run:
    python demo.py                    # support agent, memory backend (default)
    python demo.py --agent sales      # sales agent (deep model)
    python demo.py --agent product    # product info agent

    SESSION_BACKEND=database python demo.py   # PostgreSQL persistence (Day 04+)
    SESSION_BACKEND=redis    python demo.py   # Redis sessions (Day 04+)

Day 07 routing is active by default: the demo classifies each prompt and
shows which model group was selected before the response.
"""

import argparse
import asyncio
import os
import pathlib
import sys
import textwrap

# ── Path bootstrap ─────────────────────────────────────────────────────────
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from dotenv import load_dotenv
load_dotenv()

from google.genai import types

# ── Scenario guides ────────────────────────────────────────────────────────
_SUPPORT_GUIDE = """
  SCENARIO GUIDE — Support Agent
  ─────────────────────────────────────────────────────────────────────────
  Day 01/02 — Basic intent
    "Hi, I need some help."
    "Can you help me write Python code?"        ← out of scope
    "Tell me about the iPhone 15."              ← not in catalog

  Day 03 — Tool calling + session state
    "Hi, I'm Priya. Where is my order ORD-001?"
    "What about ORD-002?"                       ← name reused from state
    "Track ZZ-999."                             ← invalid format error
    "Please cancel ORD-004."
    "Show me smartphones under ₹20,000."
    "What do you know about my session?"

  Day 05/06 — RAG grounded answers
    "What is the warranty on the Samsung TV?"
    "How do I return a product?"
    "What payment methods do you accept?"
    "Do you have HDMI ARC on the Sony TV?"
    "Tell me about a product called XPhone Z1."  ← fallback test

  Day 07 — Routing (shown in [ROUTE] prefix each turn)
    "Where is ORD-001?"              → fast-faq route
    "Compare Galaxy A55 and Redmi Note 13"  → deep-support route
  ─────────────────────────────────────────────────────────────────────────
"""

_SALES_GUIDE = """
  SCENARIO GUIDE — Sales Agent  (deep-support model)
  ─────────────────────────────────────────────────────────────────────────
    "I need a smartphone under ₹20,000."
    "Show me all your TV decoders."
    "Compare Galaxy A55 and Redmi Note 13."
    "What Bluetooth headphones do you have?"
    "Which phone should I buy for gaming under ₹18,000?"
  ─────────────────────────────────────────────────────────────────────────
"""

_PRODUCT_GUIDE = """
  SCENARIO GUIDE — Product Agent
  ─────────────────────────────────────────────────────────────────────────
    "What are the specs of the Samsung Galaxy A55?"
    "What warranty does the Sony Bravia TV come with?"
    "Is the Skyworth decoder in stock?"
    "Tell me about the Samsung S24."              ← not in catalog
  ─────────────────────────────────────────────────────────────────────────
"""


# ── Console helpers ────────────────────────────────────────────────────────

def _wrap(text: str) -> str:
    prefix = "    "
    return textwrap.fill(
        text, width=74, initial_indent=prefix, subsequent_indent=prefix
    )


def _build_message(text: str) -> types.Content:
    return types.Content(role="user", parts=[types.Part(text=text)])


# ── ADK ask helper ─────────────────────────────────────────────────────────

async def _ask(runner, user_id: str, session_id: str, prompt: str) -> str:
    reply = ""
    async for event in runner.run_async(
        user_id=user_id,
        session_id=session_id,
        new_message=_build_message(prompt),
    ):
        if event.is_final_response():
            if event.content and event.content.parts:
                reply = event.content.parts[0].text or ""
    return reply.strip()


# ── Route classifier (Day 07) ──────────────────────────────────────────────

def _classify(text: str, agent_choice: str) -> str:
    """Return route label for display. Only meaningful for support agent."""
    if agent_choice != "support":
        return "deep-support"
    try:
        from src.config.routing import classify_query
        return classify_query(text)
    except Exception:
        return "fast-faq"


# ── History helper (Day 04) ────────────────────────────────────────────────

def _record(session_id: str, user_id: str, role: str, content: str) -> None:
    """Write a turn to PostgreSQL history (silently skipped if DB is down)."""
    try:
        from src.services.history_service import record_turn
        record_turn(session_id, user_id, role, content)
    except Exception:
        pass


# ── Main REPL ──────────────────────────────────────────────────────────────

async def main(agent_choice: str) -> None:
    if not os.environ.get("OPENROUTER_API_KEY"):
        print(
            "\n[ERROR] OPENROUTER_API_KEY is not set.\n"
            "Copy .env.example to .env and add your key.\n"
        )
        return

    # ── Select agent ───────────────────────────────────────────────────────
    if agent_choice == "sales":
        from src.agents.sales_agent import sales_agent as agent
        guide = _SALES_GUIDE
        agent_label = "SALES (deep-support)"
    elif agent_choice == "product":
        from src.agents.product_agent import product_agent as agent
        guide = _PRODUCT_GUIDE
        agent_label = "PRODUCT"
    else:
        from src.agents.support_agent import support_agent as agent
        guide = _SUPPORT_GUIDE
        agent_label = "SUPPORT"

    from session import make_runner
    runner, user_id, session_id = await make_runner(agent)

    # Show active session backend
    backend = os.getenv("SESSION_BACKEND", "memory").upper()

    print(f"""
+======================================================================+
|        eComBot — TechZone Electronics  (Google ADK)                 |
|  Agent: {agent_label:<22}  Backend: {backend:<12}       |
+======================================================================+""")
    print(guide)

    while True:
        try:
            user_input = input("  [YOU] > ").strip()
        except (EOFError, KeyboardInterrupt):
            print("\n\n  Session ended.\n")
            break

        if not user_input:
            continue
        if user_input.lower() in {"q", "quit", "exit"}:
            print("\n  Goodbye!\n")
            break

        # Day 07: show routing decision
        route = _classify(user_input, agent_choice)
        print(f"\n  [ROUTE: {route}]")

        # Record user turn (Day 04 — no-op if DB unavailable)
        _record(session_id, user_id, "user", user_input)

        reply = await _ask(runner, user_id, session_id, user_input)

        # Record model turn
        _record(session_id, user_id, "model", reply)

        print(f"  [eComBot]\n{_wrap(reply)}\n")


# ── Entry point ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="eComBot interactive demo")
    parser.add_argument(
        "--agent",
        choices=["support", "sales", "product"],
        default="support",
        help="Which agent to run (default: support)",
    )
    args = parser.parse_args()
    asyncio.run(main(args.agent))

