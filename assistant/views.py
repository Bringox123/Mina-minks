"""
POST /api/assistant: one chat turn (ARCHITECTURE §9.1).

rate limit -> sanitise history -> (medical? rules) -> LLM -> parse -> validate
-> (any failure: rules) -> enrich from store -> {reply, recommendation, quick_replies, mode}

Read-only by design: this app never imports `booking`.
"""
from __future__ import annotations

import logging
import time
from typing import Any

from django.conf import settings
from django.core.cache import cache
from django.http import HttpRequest, JsonResponse

from catalog.selectors import get_active_menu, get_opening_hours
from core.errors import BadRequest, RateLimited
from core.http import api_view, client_ip, parse_json

from . import llm, prompts, rules
from .validate import enrich, parse_model_output, validate_response

logger = logging.getLogger("minaminks")

MAX_HISTORY = 10
MAX_MESSAGE_CHARS = 500


def _rate_limit(request: HttpRequest) -> None:
    """Fixed one-minute window per client IP, in the Django cache (no storage needed)."""
    bucket = int(time.time() // 60)
    key = f"assistant-rl:{client_ip(request)}:{bucket}"
    count = cache.get_or_set(key, 0, timeout=70)
    if count >= settings.ASSISTANT_RATE_LIMIT_PER_MIN:
        raise RateLimited()
    try:
        cache.incr(key)
    except ValueError:
        cache.set(key, 1, timeout=70)


def _clean_history(raw: Any) -> list[dict[str, str]]:
    if not isinstance(raw, list):
        raise BadRequest("messages must be a list.")
    history: list[dict[str, str]] = []
    for m in raw[-MAX_HISTORY:]:
        if not isinstance(m, dict):
            continue
        role, content = m.get("role"), m.get("content")
        if role not in ("user", "assistant") or not isinstance(content, str) or not content.strip():
            continue
        history.append({"role": role, "content": content.strip()[:MAX_MESSAGE_CHARS]})
    return history


@api_view("POST")
def assistant(request: HttpRequest) -> JsonResponse:
    _rate_limit(request)
    body = parse_json(request)
    history = _clean_history(body.get("messages", []))
    menu = get_active_menu()
    by_slug = {s.slug: s for s in menu}

    started = time.monotonic()
    mode = "quick-match"
    response: dict[str, Any] | None = None
    last_user = next((m["content"] for m in reversed(history) if m["role"] == "user"), "")
    safety_override = bool(last_user and rules.MEDICAL.search(last_user))

    if llm.is_configured() and history and not safety_override:
        try:
            system = prompts.build_system_prompt(menu, get_opening_hours())
            raw = llm.call(prompts.build_messages(system, history))
            parsed = parse_model_output(raw)
            response = validate_response(parsed, by_slug) if parsed else None
            if response is not None:
                mode = "ai"
        except llm.LLMError as exc:
            logger.info("assistant LLM failed (%s), using quick-match", exc)

    if response is None:
        response = rules.recommend(history, menu)

    response = enrich(response, by_slug)
    response["mode"] = mode
    logger.info("assistant mode=%s latency_ms=%d", mode, (time.monotonic() - started) * 1000)
    return JsonResponse(response)
