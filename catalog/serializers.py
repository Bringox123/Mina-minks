from __future__ import annotations

from decimal import Decimal
from typing import Any

from data.records import Look, OpeningHours, Service

from .content import SERVICE_GROUPS

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def money(value: Decimal | None) -> str | None:
    """Money as a decimal string (ARCH §10.1): Decimal('280') -> '280.00'."""
    return None if value is None else f"{value:.2f}"


def service_json(s: Service) -> dict[str, Any]:
    return {
        "slug": s.slug,
        "name": s.name,
        "category": s.category,
        "group": SERVICE_GROUPS.get(s.category, "other"),
        "price_ghs": money(s.price_ghs),
        "duration_min": s.duration_min,
        "tagline": s.tagline,
        "description": s.description,
        "intensity": s.intensity,
        "best_for": list(s.best_for),
        "maintenance": s.maintenance,
        "refill_every": s.refill_every,
        "is_refill": s.is_refill,
        "image": s.image,
    }


def look_json(l: Look) -> dict[str, Any]:
    return {
        "id": l.id,
        "service": l.service_slug,
        "style": l.style,
        "caption": l.caption,
        "alt": l.alt,
        "image": l.image,
    }


def hours_json(hours: dict[int, OpeningHours]) -> list[dict[str, Any]]:
    out = []
    for weekday in range(7):
        h = hours.get(weekday)
        out.append(
            {
                "weekday": weekday,
                "name": WEEKDAYS[weekday],
                "open_min": h.open_min if h else None,
                "close_min": h.close_min if h else None,
            }
        )
    return out
