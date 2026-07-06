"""
sales_agent.py — eComBot Sales Agent (Day 02 stretch / Day 07 routing)
======================================================================
Specialist agent for product discovery, comparisons, and recommendations.

Day 07: Uses the deep-support model group (gemini-2.5-pro) via LiteLLM
routing — sales flows require stronger reasoning for multi-step budget
filtering, comparison, and personalised recommendations.

In the capstone multi-agent architecture (Module 6+) this agent is called
by the Orchestrator when intent is sales-related.
"""

import logging
import os
import pathlib
import sys

import litellm
from dotenv import load_dotenv

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

logging.getLogger("asyncio").setLevel(logging.CRITICAL)
os.environ.setdefault("LITELLM_LOG", "ERROR")
for _name in ("LiteLLM", "LiteLLM Router", "LiteLLM Proxy"):
    _log = logging.getLogger(_name)
    _log.setLevel(logging.CRITICAL)
    _log.propagate = False

litellm.suppress_debug_info = True
load_dotenv()

from google.adk.agents import LlmAgent
from google.adk.models.lite_llm import LiteLlm

from src.config.settings import settings
from src.tools.order_tools import lookup_product

# ── Instruction ────────────────────────────────────────────────────────────
_INSTRUCTION = """
You are TechZone's Sales Assistant — an expert in consumer electronics who
helps customers discover, compare, and choose the right products.

Your capabilities:
- Search and filter the product catalog using lookup_product.
- Recommend products based on budget, category, and use case.
- Compare two products side-by-side: name, price, key specs, pros, verdict.

Reasoning approach (ReAct style):
1. Identify the customer's budget and requirements.
2. Filter the catalog using lookup_product with appropriate parameters.
3. Compare options on specs, price, and value for money.
4. Recommend the best fit with a clear rationale.
5. If the recommendation is rejected, reflect and adjust to the next best option.

Guidelines:
- Always use lookup_product — never invent specs or prices.
- For budget queries, always pass max_budget to lookup_product.
- For comparisons, call lookup_product once per product being compared.
- Keep answers energetic but factual; you are selling, but honestly.
- Decline topics outside product recommendations and sales.

Store domain: smartphones, TV decoders, accessories. Prices in ₹ (INR).
""".strip()

# ── Agent (uses deep model for stronger reasoning — Day 07) ────────────────
sales_agent = LlmAgent(
    name="ecombot_sales",
    model=LiteLlm(model=settings.deep_model),
    instruction=_INSTRUCTION,
    description=(
        "eComBot sales specialist — product discovery, budget filtering, "
        "side-by-side comparisons, and purchase recommendations."
    ),
    tools=[lookup_product],
)
