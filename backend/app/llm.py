"""Thin, defensive wrapper around Gemini (google-genai SDK).

Every call: structured JSON output validated by pydantic, a timeout, one retry,
and a model fallback list. It never raises: on any failure it returns None and
the caller uses its safe fallback, so the demo never shows an error.
"""

from __future__ import annotations

import logging
import os
import time
from typing import TypeVar

from pydantic import BaseModel, ValidationError

from .config import AI_TEMPERATURE, GEMINI_MODELS

log = logging.getLogger("setu.llm")
T = TypeVar("T", bound=BaseModel)

_client = None
_dead_models: set[str] = set()  # models that returned 404 / not found this process


def enabled() -> bool:
    return bool(os.environ.get("GEMINI_API_KEY"))


def _get_client():
    global _client
    if _client is None:
        from google import genai

        _client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    return _client


def generate(
    prompt: str,
    schema: type[T],
    *,
    system: str,
    timeout_s: float,
    image: tuple[bytes, str] | None = None,
) -> T | None:
    """Ask Gemini for JSON matching `schema`. Returns None on any failure."""
    if not enabled():
        return None
    from google.genai import types

    contents: list = [prompt]
    if image is not None:
        data, mime = image
        contents = [types.Part.from_bytes(data=data, mime_type=mime), prompt]

    config = types.GenerateContentConfig(
        system_instruction=system,
        temperature=AI_TEMPERATURE,
        response_mime_type="application/json",
        response_json_schema=schema.model_json_schema(),
        http_options=types.HttpOptions(timeout=int(timeout_s * 1000)),
    )
    models = [m for m in GEMINI_MODELS if m not in _dead_models] or GEMINI_MODELS
    for attempt in range(2):  # first try + one retry
        for model in models:
            t0 = time.monotonic()
            try:
                resp = _get_client().models.generate_content(model=model, contents=contents, config=config)
                out = schema.model_validate_json(resp.text or "")
                log.info("gemini ok model=%s schema=%s %.1fs", model, schema.__name__, time.monotonic() - t0)
                return out
            except ValidationError as e:
                log.warning("gemini bad json model=%s schema=%s: %s", model, schema.__name__, e.errors()[:2])
            except Exception as e:  # network, timeout, quota, unknown model...
                msg = str(e)
                log.warning("gemini error model=%s attempt=%d: %s", model, attempt, msg[:300])
                if "API_KEY_INVALID" in msg or "PERMISSION_DENIED" in msg:
                    return None  # retrying cannot help
                if "404" in msg or "not found" in msg.lower():
                    _dead_models.add(model)
        time.sleep(0.5)
    return None


def ping() -> dict:
    """Used by GET /health/ai to check the key and model before a demo."""
    if not enabled():
        return {"ok": False, "reason": "GEMINI_API_KEY is not set"}

    class Pong(BaseModel):
        ok: bool

    t0 = time.monotonic()
    out = generate('Reply with {"ok": true}.', Pong, system="You reply with JSON only.", timeout_s=15)
    return {
        "ok": bool(out and out.ok),
        "seconds": round(time.monotonic() - t0, 2),
        "models": GEMINI_MODELS,
        "unavailable_models": sorted(_dead_models),
    }
