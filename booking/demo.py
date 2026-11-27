"""
Demo data: a few sample bookings so the timetable and dashboard aren't empty
(ARCHITECTURE §6.4). They go through the store's atomic hold -> confirm path,
so slot blocks are consistent exactly as for real bookings.

Fixed references make the demo easy to drive:
- MM-DEMO : a COMPLETED Hybrid set from a few days ago -> aftercare page
            (phone 024 123 4567)
- MM-NEXT : an upcoming MM Classic (phone 024 123 4567)
"""
from __future__ import annotations

import uuid
from datetime import date, datetime, timedelta

from django.conf import settings
from django.utils import timezone

from catalog.selectors import get_service_any
from data import get_store
from data.errors import SlotConflict
from data.records import Booking, Hold

from .availability import blocks_for
from .services import today

DEMO_PHONE = "+233241234567"

# (days from the first open day, start "HH:MM", service, name, notes, reference)
UPCOMING = [
    (0, "09:00", "mega-volume", "Efua Mensah", "", None),
    (0, "13:30", "classic-refill", "Akosua Boateng", "", None),
    (1, "10:00", "mm-classic", "Ama Kufuor", "First set, a little nervous", "MM-NEXT"),
    (1, "14:00", "volume", "Adwoa Asante", "", None),
    (2, "11:00", "hybrid", "Abena Owusu", "Sensitive eyes, please check", None),
    (3, "09:30", "wet-set", "Esi Darko", "", None),
]


def _open_days(start: date, count: int, forward: bool = True) -> list[date]:
    hours = get_store().get_opening_hours()
    days: list[date] = []
    cursor = start
    while len(days) < count:
        if cursor.weekday() in hours:
            days.append(cursor)
        cursor += timedelta(days=1 if forward else -1)
    return days


def _hhmm(value: str) -> int:
    h, m = value.split(":")
    return int(h) * 60 + int(m)


def _book(
    service_slug: str, day: date, start_min: int, name: str, notes: str, now: datetime,
    reference: str | None = None, status: str = "confirmed",
) -> Booking | None:
    store = get_store()
    service = get_service_any(service_slug)
    if service is None:
        return None
    end_min = start_min + service.duration_min + settings.BUFFER_MIN
    blocks = blocks_for(start_min, end_min, settings.SLOT_STEP_MIN)
    hold = Hold(
        token=uuid.uuid4().hex, service_slug=service.slug, date=day, start_min=start_min, end_min=end_min,
        expires_at=now + timedelta(minutes=5), created_at=now,
    )
    try:
        store.insert_hold(hold, blocks)
    except SlotConflict:
        return None
    booking = Booking(
        reference=reference or f"MM-D{uuid.uuid4().hex[:3].upper()}",
        service_slug=service.slug, service_name=service.name, price_ghs=service.price_ghs,
        duration_min=service.duration_min, date=day, start_min=start_min, end_min=end_min,
        client_name=name, client_phone=DEMO_PHONE, client_email="", notes=notes,
        status="confirmed", deposit_paid=True, hold_token=hold.token, created_at=now, updated_at=now,
    )
    booking, _ = store.confirm_hold(hold.token, booking, blocks, now)
    if status != "confirmed":
        booking = store.update_booking_status(
            booking.reference, status, {"confirmed"}, release_blocks=status in ("cancelled", "no_show"), now=now
        )
    return booking


def seed_demo_bookings(now: datetime | None = None) -> list[Booking]:
    """Idempotent: does nothing if MM-NEXT already exists."""
    now = now or timezone.now()
    store = get_store()
    if store.get_booking("MM-NEXT") is not None:
        return []
    created: list[Booking] = []
    first = today(now) + timedelta(days=1)
    upcoming_days = _open_days(first, 4)
    for offset, start, slug, name, notes, ref in UPCOMING:
        b = _book(slug, upcoming_days[offset], _hhmm(start), name, notes, now, reference=ref)
        if b:
            created.append(b)
    past_day = _open_days(today(now) - timedelta(days=2), 1, forward=False)[0]
    b = _book("hybrid", past_day, _hhmm("10:00"), "Ama Kufuor", "", now, reference="MM-DEMO", status="completed")
    if b:
        created.append(b)
    return created
