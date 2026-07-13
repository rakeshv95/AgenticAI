"""
orchestrator.py — eComBot Orchestrator Agent (Day 09)
======================================================
Planner-Executor pattern: the Orchestrator receives all user messages,
classifies intent, and delegates to the right specialist via delegation tools.

Architecture:
    User message
       ↓
  Orchestrator (intent classification + delegation)
       ├── delegate_to_support() → Support Agent (orders, returns, complaints)
       └── delegate_to_sales()   → Sales Agent (recommendations, comparisons)

The delegation tools spin up a fresh Runner + session for each specialist
call and return the specialist's reply as plain text — identical to the
Day 09 TravelBot demo pattern.

ADK Web:
    adk web .   ← discovers root_agent (= orchestrator) automatically
"""

import logging
import os
import pathlib
import sys
import uuid

import litellm
from dotenv import load_dotenv

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

logging.getLogger("asyncio").setLevel(logging.CRITICAL)
os.environ.setdefault("LITELLM_LOG", "ERROR")
for _n in ("LiteLLM", "LiteLLM Router", "LiteLLM Proxy"):
    _l = logging.getLogger(_n)
    _l.setLevel(logging.CRITICAL)
    _l.propagate = False

litellm.suppress_debug_info = True
load_dotenv()

from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm
from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from src.config.settings import settings

_log = logging.getLogger(__name__)

APP_NAME = settings.app_name


# ── Delegation helpers ─────────────────────────────────────────────────────

def _build_msg(text: str) -> types.Content:
    return types.Content(role="user", parts=[types.Part(text=text)])


async def _run_specialist(agent: LlmAgent, message: str) -> str:
    """Spin up a one-shot session for a specialist agent and return its reply."""
    svc = InMemorySessionService()
    runner = Runner(agent=agent, app_name=APP_NAME, session_service=svc)
    uid = f"orch-{uuid.uuid4().hex[:6]}"
    sid = f"specialist-{uuid.uuid4().hex[:8]}"
    await svc.create_session(app_name=APP_NAME, user_id=uid, session_id=sid)
    reply = ""
    async for event in runner.run_async(
        user_id=uid, session_id=sid, new_message=_build_msg(message)
    ):
        if event.is_final_response() and event.content and event.content.parts:
            reply = event.content.parts[0].text or ""
    return reply.strip() or "[No response from specialist]"


# ── Delegation tools (called by the Orchestrator LLM) ─────────────────────

async def delegate_to_support(message: str) -> str:
    """
    Delegate a customer support request to the Support specialist agent.
    Use for: order status, order cancellation, delivery issues, returns,
    complaints, account queries, and product availability.

    Args:
        message: The customer's message exactly as they sent it.

    Returns:
        The Support Agent's full text response.
    """
    from src.agents.support_agent import support_agent
    _log.info("[Orchestrator] → Support Agent: %s", message[:60])
    return await _run_specialist(support_agent, message)


async def delegate_to_sales(message: str) -> str:
    """
    Delegate a product sales request to the Sales specialist agent.
    Use for: product recommendations, budget comparisons, "which phone
    should I buy", feature questions for purchasing decisions, upsell.

    Args:
        message: The customer's message exactly as they sent it.

    Returns:
        The Sales Agent's full text response.
    """
    from src.agents.sales_agent import sales_agent
    _log.info("[Orchestrator] → Sales Agent: %s", message[:60])
    return await _run_specialist(sales_agent, message)


# ── Orchestrator instruction ───────────────────────────────────────────────

_ORCHESTRATOR_INSTRUCTION = """
You are eComBot's Orchestrator — the front door for all customer interactions
at TechZone electronics store.

Your sole job is to classify intent and delegate:
- ORDER / SUPPORT questions → call delegate_to_support
  Examples: "Where is my order?", "Cancel ORD-002", "My product arrived broken",
            "What is the return policy?", "Is the Samsung charger in stock?"

- PRODUCT / SALES questions → call delegate_to_sales
  Examples: "Compare Galaxy A55 vs Redmi Note 13", "Best phone under ₹20,000",
            "What TV should I buy?", "Recommend wireless headphones"

- GREETINGS and very basic meta questions → answer directly and briefly.
  Examples: "Hi", "What can you help me with?", "Are you a bot?"

Rules:
- Never answer support or sales questions yourself — always delegate.
- Pass the customer's exact message to the delegation tool unchanged.
- After the specialist replies, relay their answer verbatim; do NOT add commentary.
- For ambiguous queries, prefer delegate_to_support.
""".strip()

# ── Orchestrator agent ────────────────────────────────────────────────────

orchestrator = LlmAgent(
    name="ecombot_orchestrator",
    model=LiteLlm(model=settings.fast_model),
    instruction=_ORCHESTRATOR_INSTRUCTION,
    description="eComBot Orchestrator — routes support and sales queries to specialists.",
    tools=[delegate_to_support, delegate_to_sales],
)

# ADK Web auto-discovery
root_agent = orchestrator
