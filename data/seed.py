"""
Sample catalog and opening hours (IMPLEMENTATION §3) loaded from JSON in data/seed/.
All values are SAMPLE data, to be confirmed with Mina before launch.
"""
from __future__ import annotations

import json
from decimal import Decimal
from functools import lru_cache
from pathlib import Path

from .records import Look, OpeningHours, SeedData, Service

SEED_DIR = Path(__file__).resolve().parent / "seed"


def _hhmm(value: str) -> int:
    hours, minutes = value.split(":")
    return int(hours) * 60 + int(minutes)


@lru_cache(maxsize=1)
def load_seed() -> SeedData:
    menu = json.loads((SEED_DIR / "sample_menu.json").read_text(encoding="utf-8"))
    hours = json.loads((SEED_DIR / "sample_hours.json").read_text(encoding="utf-8"))

    services = tuple(
        Service(
            slug=s["slug"],
            name=s["name"],
            category=s["category"],
            price_ghs=None if s["price_ghs"] is None else Decimal(str(s["price_ghs"])),
            duration_min=int(s["duration_min"]),
            description=s.get("description", ""),
            tagline=s.get("tagline", ""),
            intensity=int(s.get("intensity", 1)),
            best_for=tuple(s.get("best_for", [])),
            maintenance=s.get("maintenance", "medium"),
            refill_every=s.get("refill_every", ""),
            is_refill=bool(s.get("is_refill", False)),
            is_active=bool(s.get("is_active", True)),
            image=s.get("image", ""),
            sort_order=i,
        )
        for i, s in enumerate(menu["services"])
    )
    looks = tuple(
        Look(
            id=l["id"],
            service_slug=l["service"],
            style=l["style"],
            caption=l["caption"],
            alt=l["alt"],
            image=l.get("image", ""),
            sort_order=i,
        )
        for i, l in enumerate(menu["looks"])
    )
    opening = tuple(
        OpeningHours(weekday=int(h["weekday"]), open_min=_hhmm(h["open"]), close_min=_hhmm(h["close"]))
        for h in hours["hours"]
    )
    return SeedData(services=services, looks=looks, hours=opening)
