"""
The only module that makes outbound HTTP calls (ARCH §4.3). Speaks the
OpenAI-compatible chat-completions format, so the provider can be swapped via
LLM_BASE_URL / LLM_MODEL / LLM_API_KEY without code changes (ADR-006).
"""
from __future__ import annotations

from collections.abc import Sequence

import httpx
from django.conf import settings


class LLMError(Exception):
    """Any failure: not configured, timeout, HTTP error, unexpected payload."""


def is_configured() -> bool:
    return bool(settings.LLM_API_KEY and settings.LLM_MODEL)


def call(messages: Sequence[dict[str, str]], *, json_mode: bool = True) -> str:
    """Return the assistant message text, or raise LLMError. Never logs message content."""
    if not is_configured():
        raise LLMError("LLM not configured")
    payload: dict = {
        "model": settings.LLM_MODEL,
        "messages": list(messages),
        "temperature": 0.4,
        "max_tokens": 500,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    try:
        response = httpx.post(
            f"{settings.LLM_BASE_URL}/chat/completions",
            json=payload,
            headers={"Authorization": f"Bearer {settings.LLM_API_KEY}"},
            timeout=settings.LLM_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        data = response.json()
        content = data["choices"][0]["message"]["content"]
    except (httpx.HTTPError, ValueError, KeyError, IndexError, TypeError) as exc:
        raise LLMError(type(exc).__name__) from exc
    if not isinstance(content, str) or not content.strip():
        raise LLMError("empty completion")
    return content
