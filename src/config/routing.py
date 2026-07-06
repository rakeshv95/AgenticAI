"""
routing.py — LiteLLM routing and fallback for eComBot (Day 07)
----------------------------------------------------------------
Two model groups mirror what a LiteLLM proxy config would define:

    fast-faq      → gemini-2.5-flash via OpenRouter
                    Used for: order lookups, simple product queries, FAQs
    deep-support  → gemini-2.5-pro via OpenRouter
                    Used for: multi-step complaints, comparisons, returns

Fallback chain:
    fast-faq  → deep-support → gpt-4o-mini (cross-provider)
    deep-support → gpt-4o-mini

classify_query(text) → "fast-faq" | "deep-support"
  A lightweight keyword heuristic that runs before the LLM call and
  selects the appropriate route.  In production this would be a small
  intent classifier; here a keyword list is clear and testable.

make_router(route) → litellm.Router
  Returns a configured Router for the given route with retries + fallback.
"""

import logging
import os
import sys
import pathlib

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

import litellm
from litellm import Router

from src.config.settings import settings

log = logging.getLogger(__name__)

# ── Route event log (cleared per-turn in demo) ─────────────────────────────
routing_log: list[dict] = []


async def _on_success(kwargs, completion_response, start_time, end_time) -> None:
    model = (
        kwargs.get("litellm_params", {}).get("model")
        or kwargs.get("model", "unknown")
    )
    ms = round((end_time - start_time).total_seconds() * 1000)
    routing_log.append({"status": "success", "model": model, "latency_ms": ms})


async def _on_failure(kwargs, completion_response, start_time, end_time) -> None:
    model = (
        kwargs.get("litellm_params", {}).get("model")
        or kwargs.get("model", "unknown")
    )
    exc = kwargs.get("exception")
    routing_log.append({
        "status": "failure",
        "model": model,
        "error": type(exc).__name__ if exc else "unknown",
    })


def enable_routing_callbacks() -> None:
    """Attach routing callbacks to litellm. Call once at startup."""
    if not isinstance(getattr(litellm, "success_callback", None), list):
        litellm.success_callback = []
    if not isinstance(getattr(litellm, "failure_callback", None), list):
        litellm.failure_callback = []
    if _on_success not in litellm.success_callback:
        litellm.success_callback.append(_on_success)
    if _on_failure not in litellm.failure_callback:
        litellm.failure_callback.append(_on_failure)


# ── Router factory ─────────────────────────────────────────────────────────

def _params(model: str, timeout: float = 30.0) -> dict:
    return {
        "model": model,
        "api_key": os.getenv("OPENROUTER_API_KEY"),
        "api_base": "https://openrouter.ai/api/v1",
        "timeout": timeout,
    }


def make_router(route: str = "fast-faq") -> Router:
    """
    Return a litellm.Router for the requested route.

    Routes:
        fast-faq     → fast_model  primary, deep_model  fallback, backup final
        deep-support → deep_model  primary, backup_model fallback

    Args:
        route: "fast-faq" or "deep-support"

    Returns:
        A configured litellm.Router instance.
    """
    if route == "deep-support":
        return Router(
            model_list=[
                {"model_name": "primary", "litellm_params": _params(settings.deep_model)},
                {"model_name": "backup",  "litellm_params": _params(settings.backup_model)},
            ],
            fallbacks=[{"primary": ["backup"]}],
            num_retries=1,
            retry_after=1,
            allowed_fails=1,
            cooldown_time=10,
        )
    # Default: fast-faq
    return Router(
        model_list=[
            {"model_name": "primary", "litellm_params": _params(settings.fast_model)},
            {"model_name": "deep",    "litellm_params": _params(settings.deep_model)},
            {"model_name": "backup",  "litellm_params": _params(settings.backup_model)},
        ],
        fallbacks=[{"primary": ["deep", "backup"]}],
        num_retries=1,
        retry_after=1,
        allowed_fails=1,
        cooldown_time=10,
    )


# ── Query classifier ───────────────────────────────────────────────────────

# Keywords that signal a complex / deep query needing the stronger model
_DEEP_KEYWORDS = frozenset([
    "compare", "comparison", "difference between", "versus", "vs",
    "recommend", "should i buy", "which is better", "help me choose",
    "complaint", "escalate", "not working", "broken", "defective", "damaged",
    "refund", "return", "exchange", "disappointed", "frustrated", "terrible",
    "multiple", "several", "all my orders", "account",
])

# Keywords that are clearly simple FAQ / lookup queries
_FAST_KEYWORDS = frozenset([
    "where is", "track", "status", "order status",
    "what is the price", "how much", "in stock", "available",
    "warranty", "specs", "specification",
    "cancel", "delivery time", "shipping",
    "hello", "hi", "hey", "help",
])


def classify_query(text: str) -> str:
    """
    Classify a user query into a routing hint.

    Returns:
        "fast-faq"     — simple lookup, FAQ, or short exchange
        "deep-support" — comparison, recommendation, complaint, multi-step flow
    """
    lower = text.lower()

    # Check deep keywords first (they take priority over fast keywords)
    for kw in _DEEP_KEYWORDS:
        if kw in lower:
            log.debug("Route: deep-support (matched keyword '%s')", kw)
            return "deep-support"

    # Long queries are generally more complex
    if len(text.split()) > 30:
        log.debug("Route: deep-support (long query, %d words)", len(text.split()))
        return "deep-support"

    log.debug("Route: fast-faq (default)")
    return "fast-faq"
