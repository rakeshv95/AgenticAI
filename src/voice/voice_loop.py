"""
voice_loop.py — eComBot Real-Time Voice Pipeline (Day 11)
=========================================================
Pipeline:  microphone → STT (OpenRouter Whisper) → eComBot agents → TTS → speaker

Run:
    python -m src.voice.voice_loop               # English (default)
    python -m src.voice.voice_loop --lang hi     # Hindi
    python -m src.voice.voice_loop --lang fr     # French
    python -m src.voice.voice_loop --text        # type instead of speaking (no mic)

Requires:
    pip install sounddevice soundfile numpy requests

STT and TTS are handled via OpenRouter REST endpoints (same API key).
The ADK agent is called exactly as in the text demo — no changes to agents.

Latency: each turn prints a breakdown (STT / agent / TTS / total).
"""

import argparse
import asyncio
import io
import json
import os
import pathlib
import sys
import time
import uuid

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2]))

from dotenv import load_dotenv
load_dotenv()

from google.adk.runners import Runner
from google.adk.sessions import InMemorySessionService
from google.genai import types

from src.config.settings import settings

APP_NAME = settings.app_name
OPENROUTER_API_KEY = os.getenv("OPENROUTER_API_KEY", "")
OPENROUTER_BASE = "https://openrouter.ai/api/v1"

# ── Language config ────────────────────────────────────────────────────────

LANGUAGE_CONFIG = {
    "en": {"name": "English",  "stt_lang": "en", "tts_voice": "alloy"},
    "hi": {"name": "Hindi",    "stt_lang": "hi", "tts_voice": "alloy"},
    "fr": {"name": "French",   "stt_lang": "fr", "tts_voice": "alloy"},
}


# ── STT via OpenRouter (Whisper) ───────────────────────────────────────────

def transcribe_audio(audio_bytes: bytes, lang: str = "en") -> str:
    """
    Send raw WAV/MP3 bytes to OpenRouter Whisper and return the transcript.
    Falls back to an empty string on failure.
    """
    import requests
    try:
        response = requests.post(
            f"{OPENROUTER_BASE}/audio/transcriptions",
            headers={"Authorization": f"Bearer {OPENROUTER_API_KEY}"},
            files={"file": ("audio.wav", audio_bytes, "audio/wav")},
            data={"model": "openai/whisper-1", "language": lang},
            timeout=15,
        )
        response.raise_for_status()
        return response.json().get("text", "").strip()
    except Exception as exc:
        print(f"  [STT error] {exc}")
        return ""


# ── TTS via OpenRouter ────────────────────────────────────────────────────

def synthesize_speech(text: str, voice: str = "alloy") -> bytes:
    """
    Send text to OpenRouter TTS and return raw MP3 bytes.
    Returns empty bytes on failure.
    """
    import requests
    try:
        response = requests.post(
            f"{OPENROUTER_BASE}/audio/speech",
            headers={
                "Authorization": f"Bearer {OPENROUTER_API_KEY}",
                "Content-Type": "application/json",
            },
            json={"model": "openai/tts-1", "input": text, "voice": voice},
            timeout=20,
        )
        response.raise_for_status()
        return response.content
    except Exception as exc:
        print(f"  [TTS error] {exc}")
        return b""


# ── Audio capture ─────────────────────────────────────────────────────────

def record_until_silence(samplerate: int = 16000, silence_s: float = 1.5) -> bytes:
    """
    Record from microphone until SILENCE_S seconds of silence is detected.
    Returns WAV bytes. Requires sounddevice + soundfile + numpy.
    """
    try:
        import numpy as np
        import sounddevice as sd
        import soundfile as sf
    except ImportError:
        raise SystemExit(
            "Install audio packages:  pip install sounddevice soundfile numpy"
        )

    chunk = int(samplerate * 0.1)
    silence_thresh = 0.02
    silence_chunks = int(silence_s / 0.1)

    print("  🎤 Listening... (speak now, pause to stop)")
    frames: list = []
    silent = 0
    recording = False

    with sd.InputStream(samplerate=samplerate, channels=1, dtype="float32") as stream:
        while True:
            data, _ = stream.read(chunk)
            rms = float(np.sqrt(np.mean(data ** 2)))
            if rms > silence_thresh:
                recording = True
                silent = 0
            if recording:
                frames.append(data.copy())
                if rms <= silence_thresh:
                    silent += 1
                    if silent >= silence_chunks:
                        break

    audio = np.concatenate(frames, axis=0)
    buf = io.BytesIO()
    sf.write(buf, audio, samplerate, format="WAV")
    return buf.getvalue()


def play_audio_bytes(audio_bytes: bytes) -> None:
    """Play MP3/WAV bytes through the default audio output."""
    try:
        import sounddevice as sd
        import soundfile as sf
        buf = io.BytesIO(audio_bytes)
        data, sr = sf.read(buf)
        sd.play(data, sr)
        sd.wait()
    except Exception as exc:
        print(f"  [Playback error] {exc}")


# ── ADK agent runner ───────────────────────────────────────────────────────

async def _build_runner():
    from src.agents.orchestrator import orchestrator
    svc = InMemorySessionService()
    runner = Runner(agent=orchestrator, app_name=APP_NAME, session_service=svc)
    uid = f"voice-{uuid.uuid4().hex[:6]}"
    sid = f"vsession-{uuid.uuid4().hex[:8]}"
    await svc.create_session(app_name=APP_NAME, user_id=uid, session_id=sid)
    return runner, uid, sid


async def _ask_agent(runner, uid: str, sid: str, text: str) -> str:
    reply = ""
    async for event in runner.run_async(
        user_id=uid,
        session_id=sid,
        new_message=types.Content(role="user", parts=[types.Part(text=text)]),
    ):
        if event.is_final_response() and event.content and event.content.parts:
            reply = event.content.parts[0].text or ""
    return reply.strip()


# ── Main voice loop ────────────────────────────────────────────────────────

async def voice_loop(lang: str = "en", text_mode: bool = False) -> None:
    if not OPENROUTER_API_KEY:
        print("[ERROR] OPENROUTER_API_KEY not set in .env")
        return

    lang_cfg = LANGUAGE_CONFIG.get(lang, LANGUAGE_CONFIG["en"])
    print(f"""
+================================================================+
|  eComBot Voice Pipeline — {lang_cfg['name']:<10}                        |
|  Pipeline: mic → STT (Whisper) → Agents → TTS → speaker       |
|  Type mode: {"ON (--text flag)" if text_mode else "OFF (speaking mode)"}                           |
+================================================================+
  Say "goodbye" or type  q  to exit.
""")

    runner, uid, sid = await _build_runner()

    turn = 0
    while True:
        t0 = time.monotonic()

        if text_mode:
            try:
                user_text = input("  [YOU] > ").strip()
            except (EOFError, KeyboardInterrupt):
                break
            if user_text.lower() in {"q", "quit", "exit", "goodbye"}:
                print("  eComBot: Goodbye!")
                break
            t_stt = 0.0
        else:
            audio = record_until_silence()
            t1 = time.monotonic()
            user_text = transcribe_audio(audio, lang=lang_cfg["stt_lang"])
            t_stt = time.monotonic() - t1
            print(f"  [YOU]  {user_text}")
            if not user_text:
                continue
            if "goodbye" in user_text.lower():
                print("  eComBot: Goodbye!")
                break

        # Agent call
        t2 = time.monotonic()
        reply_text = await _ask_agent(runner, uid, sid, user_text)
        t_agent = time.monotonic() - t2
        print(f"  [eComBot] {reply_text}")

        # TTS
        t3 = time.monotonic()
        if not text_mode:
            audio_out = synthesize_speech(reply_text, voice=lang_cfg["tts_voice"])
            t_tts = time.monotonic() - t3
            play_audio_bytes(audio_out)
        else:
            t_tts = 0.0

        t_total = time.monotonic() - t0
        print(
            f"  ⏱ STT {t_stt*1000:.0f}ms | Agent {t_agent*1000:.0f}ms | "
            f"TTS {t_tts*1000:.0f}ms | Total {t_total*1000:.0f}ms\n"
        )
        turn += 1


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="eComBot voice loop")
    parser.add_argument("--lang", choices=["en", "hi", "fr"], default="en")
    parser.add_argument("--text", action="store_true", help="Type instead of speaking")
    args = parser.parse_args()
    asyncio.run(voice_loop(lang=args.lang, text_mode=args.text))
