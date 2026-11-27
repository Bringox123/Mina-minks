from __future__ import annotations

from datetime import datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal
from typing import Any

from catalog.content import CHANGE_NOTICE_HOURS, DEPOSIT_RATE
from catalog.selectors import get_service_any
from catalog.serializers import money
from core.phone import mask_phone
from data.records import Booking, Hold

from . import aftercare
from .availability import to_label
from .refs import access_key
from .services import local_now


def hold_json(hold: Hold, now: datetime) -> dict[str, Any]:
    remaining = max(0, int((hold.expires_at - now).total_seconds()))
    return {
        "token": hold.token,
        "service": hold.service_slug,
        "date": hold.date.isoformat(),
        "start_min": hold.start_min,
        "end_min": hold.end_min,
        "label": to_label(hold.start_min),
        "expires_at": hold.expires_at.isoformat(),
        # Clients count down from this, which avoids trusting their clock against ours.
        "ttl_seconds": remaining,
    }


def deposit_for(price: Decimal | None) -> str | None:
    if price is None:
        return None
    return money((price * DEPOSIT_RATE).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP))


def booking_public(booking: Booking, now: datetime) -> dict[str, Any]:
    """What a client may see about her own booking. No full phone number, no notes."""
    service = get_service_any(booking.service_slug)
    start_local = datetime.combine(booking.date, datetime.min.time()) + timedelta(minutes=booking.start_min)
    changes_until = start_local - timedelta(hours=CHANGE_NOTICE_HOURS)
    now_local = local_now(now).replace(tzinfo=None)
    keep_dry = aftercare.keep_dry_until(booking.date, booking.service_end_min)
    refill_start, refill_end = aftercare.refill_window(booking.date)
    refills, ask_mina = aftercare.refill_options(booking.service_slug)
    return {
        "reference": booking.reference,
        "key": access_key(booking.reference),
        "status": booking.status,
        "service": {
            "slug": booking.service_slug,
            "name": booking.service_name,
            "category": service.category if service else "",
            "is_refill": service.is_refill if service else False,
            "image": service.image if service else "",
        },
        "date": booking.date.isoformat(),
        "start_min": booking.start_min,
        "service_end_min": booking.service_end_min,
        "end_min": booking.end_min,
        "label": to_label(booking.start_min),
        "end_label": to_label(booking.service_end_min),
        "price_ghs": money(booking.price_ghs),
        "deposit_ghs": deposit_for(booking.price_ghs),
        "deposit_paid": booking.deposit_paid,
        "deposit_simulated": True,
        "first_name": booking.client_name.strip().split(" ")[0] if booking.client_name.strip() else "",
        "phone_masked": mask_phone(booking.client_phone),
        "changes_allowed_until": changes_until.isoformat(timespec="minutes"),
        "can_change": booking.status in ("pending", "confirmed") and now_local < changes_until,
        "aftercare": {
            "keep_dry_until": keep_dry.isoformat(timespec="minutes"),
            "refill_window": {"start": refill_start.isoformat(), "end": refill_end.isoformat()},
            "refill_late": aftercare.is_late_for_refill(booking.date, now_local.date()),
            "refill_services": refills,
            "refill_ask_mina": ask_mina,
        },
    }


def booking_studio(booking: Booking, now: datetime) -> dict[str, Any]:
    """Mina's view: includes contact details and notes. Only ever sent to staff."""
    data = booking_public(booking, now)
    data.update(
        {
            "client_name": booking.client_name,
            "client_phone": booking.client_phone,
            "client_email": booking.client_email,
            "notes": booking.notes,
            "created_at": booking.created_at.isoformat(),
            "updated_at": booking.updated_at.isoformat(),
            "duration_min": booking.duration_min,
        }
    )
    return data
