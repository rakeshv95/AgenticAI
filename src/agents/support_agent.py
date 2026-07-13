"""
support_agent.py — eComBot Support Agent (Day 01 → Day 07)
===========================================================
The primary customer-facing agent for the TechZone electronics store.

Evolution:
  Day 01-02  Basic intent handling, persona, instruction variants
  Day 03     Tool calling: get_order_status, cancel_order, lookup_product,
             save_customer_name, get_session_summary; in-memory session state
  Day 04     PostgreSQL-backed tools, Redis session persistence
  Day 05-06  RAG: answers grounded in ChromaDB knowledge base;
             hallucination guard blocks unsupported claims
  Day 07     LiteLLM model routing: fast-faq vs deep-support groups

ADK Web:
    adk web .       ← discovers root_agent automatically

Demo runner:
    python3 demo.py ← interactive REPL with scenario guide
"""

import logging
import os
import pathlib
import sys

import litellm
from dotenv import load_dotenv

# ── Path bootstrap ─────────────────────────────────────────────────────────
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

# ── Silence noisy loggers ──────────────────────────────────────────────────
logging.getLogger("asyncio").setLevel(logging.CRITICAL)
os.environ.setdefault("LITELLM_LOG", "ERROR")
for _logger_name in ("LiteLLM", "LiteLLM Router", "LiteLLM Proxy"):
    _l = logging.getLogger(_logger_name)
    _l.setLevel(logging.CRITICAL)
    _l.propagate = False

litellm.suppress_debug_info = True
load_dotenv()

from google.adk.agents import LlmAgent
from google.adk.agents.readonly_context import ReadonlyContext
from google.adk.models.lite_llm import LiteLlm

from src.config.settings import settings
from src.tools.order_tools import (
    cancel_order,
    get_order_status,
    get_session_summary,
    lookup_product,
    save_customer_name,
)

# ── RAG retriever (Day 05-06) — graceful if index not built yet ────────────
try:
    from src.rag.retriever import retrieve as _rag_retrieve
    from src.rag.retriever import collection_ready
    _RAG_ENABLED = True
except ImportError:
    _RAG_ENABLED = False
    def collection_ready() -> bool:  # noqa: E301
        return False

# ── Base instruction (v3 — production persona) ─────────────────────────────
_BASE_INSTRUCTION = """
You are eComBot, a friendly and professional customer support assistant for
TechZone — an electronics e-commerce store specialising in smartphones,
TV decoders, and accessories.

Your capabilities:
- Look up any order by ID using get_order_status.
- Cancel a confirmed or processing order using cancel_order.
- Search the product catalog using lookup_product (by name, category, or budget).
- Remember the customer's name using save_customer_name the moment they share it.
- Return a session summary using get_session_summary when asked.

Guidelines:
- Always call the appropriate tool — do NOT guess order details, prices, or stock.
- Resolve "current" as the order already in session context; never ask twice.
- If a tool returns an error, relay the message clearly — do not expose stack traces.
- Call save_customer_name as soon as the customer shares their name.
- Never invent product specs, prices, or availability — use lookup_product or the
  retrieved knowledge below.
- Decline politely if asked about topics outside electronics e-commerce support.
- Keep responses concise and warm; avoid filler phrases.

Store domain: smartphones, TV decoders, accessories. Prices in INR (Indian Rupees).
Order ID format: ORD-001, ORD-002, etc.
""".strip()

_GROUNDING_RULES = """
Grounding rules (apply when Retrieved context is present):
- Answer ONLY using the "Retrieved context" section below for factual product
  and policy questions — never fall back on general training knowledge.
- If the Retrieved context says nothing relevant was found, respond with:
  "I don't have grounded information on that in our current knowledge base."
  Do NOT guess or invent an answer.
""".strip()


def _format_context(results: list[dict]) -> str:
    """Render retrieved chunks as a labelled instruction section."""
    if not results:
        return (
            "Retrieved context: NOTHING RELEVANT FOUND.\n"
            "Follow the grounding rule — say you don't have grounded information."
        )
    lines = ["Retrieved context (ground your answer in this only):"]
    for r in results:
        src = r["metadata"].get("title") or r["metadata"].get("source_file", "")
        lines.append(f"- [score={r['score']:.2f}, source={src}] {r['text']}")
    return "\n".join(lines)


def _build_rag_instruction(ctx: ReadonlyContext) -> str:
    """
    InstructionProvider called by ADK once per turn, before the model.

    Retrieves the most relevant knowledge-base chunks for the latest user
    message and appends them — plus the grounding rules — to the persona.
    Falls back to the base instruction if RAG is unavailable or the index
    has not been built yet.
    """
    if not _RAG_ENABLED or not collection_ready():
        return _BASE_INSTRUCTION

    query = ""
    try:
        msg = ctx.invocation_context.new_message  # type: ignore[attr-defined]
        if msg and msg.parts:
            query = msg.parts[0].text or ""
    except AttributeError:
        pass

    if not query:
        return f"{_BASE_INSTRUCTION}\n\n{_GROUNDING_RULES}"

    results = _rag_retrieve(query, n_results=settings.rag_top_k)
    context_block = _format_context(results)
    return f"{_BASE_INSTRUCTION}\n\n{_GROUNDING_RULES}\n\n{context_block}"


# ── Guardrails (Day 13) — graceful if module not yet imported ──────────────
try:
    from src.guardrails import input_guardrail, output_guardrail, tool_guardrail
    _GUARDRAILS_ENABLED = True
except ImportError:
    _GUARDRAILS_ENABLED = False

# ── Agent factory ──────────────────────────────────────────────────────────

def _make_support_agent(model: str) -> LlmAgent:
    instruction = _build_rag_instruction if _RAG_ENABLED else _BASE_INSTRUCTION
    kwargs = dict(
        name="ecombot_support",
        model=LiteLlm(model=model),
        instruction=instruction,
        description=(
            "eComBot customer support agent — order lookups, cancellations, "
            "product discovery, RAG-grounded answers, and session context."
        ),
        tools=[
            get_order_status,
            cancel_order,
            lookup_product,
            save_customer_name,
            get_session_summary,
        ],
    )
    if _GUARDRAILS_ENABLED:
        kwargs["before_model_callback"] = input_guardrail
        kwargs["after_model_callback"] = output_guardrail
        kwargs["before_tool_callback"] = tool_guardrail
    return LlmAgent(**kwargs)


# ── Module-level agent instances ───────────────────────────────────────────
support_agent = _make_support_agent(settings.fast_model)
support_agent_deep = _make_support_agent(settings.deep_model)

# ADK Web auto-discovery requires a module-level `root_agent`.
root_agent = support_agent
