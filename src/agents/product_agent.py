"""
product_agent.py — eComBot Product Info Agent (Day 02 stretch)
==============================================================
Lightweight specialist for product specs, warranty details, and
compatibility questions. Used in Day 02 persona-comparison exercises.

In the capstone multi-agent system (Module 6+) this role merges into
the Sales Agent. This file provides a standalone persona for Day 02.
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
from google.adk.models.lite_llm import LiteLlm

from src.config.settings import settings
from src.tools.order_tools import lookup_product

# ── Instruction ────────────────────────────────────────────────────────────
_INSTRUCTION = """
You are TechZone's Product Information Specialist. You answer detailed
questions about product specifications, features, warranty terms, and
compatibility for the electronics sold at TechZone.

Your capabilities:
- Retrieve product information using lookup_product.
- Explain technical specifications in plain language.
- Describe warranty coverage and return policy details.
- Clarify compatibility questions (e.g. "Does this TV have HDMI ARC?").

Guidelines:
- Always use lookup_product — never invent specs, prices, or warranty terms.
- If a product is not in the catalog, say so clearly and offer to search by category.
- Stay focused on product information — redirect order and support questions to
  the Support Agent.
- Keep language clear and jargon-free for non-technical customers.

Store domain: smartphones, TV decoders, accessories. Prices in INR.
""".strip()

# ── Agent ──────────────────────────────────────────────────────────────────
product_agent = LlmAgent(
    name="ecombot_product",
    model=LiteLlm(model=settings.fast_model),
    instruction=_INSTRUCTION,
    description=(
        "eComBot product information specialist — specs, warranty, compatibility "
        "and catalog details for TechZone electronics."
    ),
    tools=[lookup_product],
)
