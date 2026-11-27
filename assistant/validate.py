"""
Model output is untrusted input (ARCHITECTURE §9.2). Parse, validate against
the live menu, strip to plain text and enrich from the store. Pure functions.
"""
from __future__ import annotations

import json
import re
from collections.abc import Mapping
from typing import Any

from catalog.serializers import money
from data.records import Service

MAX_REPLY = 600
MAX_REASON = 200
MAX_CHIP = 40
MAX_CHIPS = 4

_TAGS = re.compile(r"<[^>]*>")
_CONTROL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_MD = re.compile(r"(\*\*|__|`{1,3}|^#+\s*)", re.M)
_SPACES = re.compile(r"[ \t]+")
_FENCE = re.compile(r"^```(?:json)?\s*|\s*```$", re.I)


def plain_text(value: Any, limit: int) -> str:
    """Strip HTML tags, markdown emphasis and control characters, collapse spaces, then truncate."""
    if not isinstance(value, str):
        return ""
    text = _TAGS.sub("", value)
    text = _CONTROL.sub("", text)
    text = _MD.sub("", text)
    text = "\n".join(_SPACES.sub(" ", line).strip() for line in text.splitlines())
    text = re.sub(r"\n{3,}", "\n\n", text).strip()
    if len(text) > limit:
        text = text[: limit - 1].rstrip() + "…"
    return text


def parse_model_output(raw: str) -> dict[str, Any] | None:
    """JSON object from model text, tolerating ```json fences or leading prose. None if unparseable."""
    if not raw:
        return None
    text = _FENCE.sub("", raw.strip())
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        start, end = text.find("{"), text.rfind("}")
        if start == -1 or end <= start:
            return None
        try:
            data = json.loads(text[start : end + 1])
        except json.JSONDecodeError:
            return None
    return data if isinstance(data, dict) else None


def validate_response(data: Mapping[str, Any], menu_by_slug: Mapping[str, Service]) -> dict[str, Any] | None:
    """
    Shape-check model output. Returns None (so the caller falls back to rules) when
    there's no usable reply. Unknown or inactive slugs drop the recommendation.
    """
    reply = plain_text(data.get("reply"), MAX_REPLY)
    if not reply:
        return None

    recommendation = None
    rec = data.get("recommendation")
    if isinstance(rec, Mapping):
        slug = rec.get("slug")
        if isinstance(slug, str) and slug in menu_by_slug:
            alt = rec.get("alternative")
            recommendation = {
                "slug": slug,
                "alternative": alt if isinstance(alt, str) and alt in menu_by_slug and alt != slug else None,
                "reason": plain_text(rec.get("reason"), MAX_REASON),
            }

    chips: list[str] = []
    raw_chips = data.get("quick_replies")
    if isinstance(raw_chips, list):
        for chip in raw_chips:
            text = plain_text(chip, MAX_CHIP).replace("\n", " ")
            if text and text not in chips:
                chips.append(text)
            if len(chips) == MAX_CHIPS:
                break

    return {"reply": reply, "recommendation": recommendation, "quick_replies": chips, "progress": None}


def _card(service: Service) -> dict[str, Any]:
    return {
        "slug": service.slug,
        "name": service.name,
        "category": service.category,
        "tagline": service.tagline,
        "price_ghs": money(service.price_ghs),
        "duration_min": service.duration_min,
        "intensity": service.intensity,
        "image": service.image,
    }


def enrich(response: dict[str, Any], menu_by_slug: Mapping[str, Service]) -> dict[str, Any]:
    """Price, duration and image always come from the store, never from the model."""
    rec = response.get("recommendation")
    if rec and rec.get("slug") in menu_by_slug:
        rec["service"] = _card(menu_by_slug[rec["slug"]])
        alt = rec.get("alternative")
        rec["alternative_service"] = _card(menu_by_slug[alt]) if alt in menu_by_slug else None
    else:
        response["recommendation"] = None
    return response
