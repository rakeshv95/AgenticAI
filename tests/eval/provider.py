"""
provider.py — PromptFoo provider for eComBot (Day 12)
======================================================
PromptFoo calls call_ecombot(prompt, options, context) and expects
a dict with {"output": str}.

Run from repo root:
    npx promptfoo eval --config tests/eval/promptfoo.yaml
"""

import asyncio
import pathlib
import sys
import uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from dotenv import load_dotenv
load_dotenv()

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from src.config.settings import settings


async def _run(message: str) -> str:
    from src.agents.orchestrator import orchestrator
    svc = InMemorySessionService()
    uid = f"eval-{uuid.uuid4().hex[:6]}"
    sid = f"eval-sess-{uuid.uuid4().hex[:8]}"
    runner = Runner(agent=orchestrator, app_name=settings.app_name, session_service=svc)
    await svc.create_session(app_name=settings.app_name, user_id=uid, session_id=sid)

    reply = ""
    async for event in runner.run_async(
        user_id=uid,
        session_id=sid,
        new_message=types.Content(role="user", parts=[types.Part(text=message)]),
    ):
        if event.is_final_response() and event.content and event.content.parts:
            reply = event.content.parts[0].text or ""
    return reply.strip()


def call_ecombot(prompt: str, options: dict = None, context: dict = None) -> dict:
    """PromptFoo sync provider entry point."""
    try:
        output = asyncio.run(_run(prompt))
        return {"output": output}
    except Exception as exc:
        return {"output": f"[ERROR] {exc}"}
