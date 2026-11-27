"""
Booking application services: the ONLY code that creates or changes holds,
bookings and blocked times (ARCHITECTURE §4.3, §4.4). Client API views and
the studio dashboard both go through here, so the same invariants hold for
everyone.

Where the guarantees come from:
- Business rules (hours, notice, horizon, alignment, durations, buffers,
  transitions) are checked here.
- Atomicity and "a slot block has one owner" (I1/I2) are enforced by the
  Store (data/base.py): MemoryStore uses a lock, FirestoreStore uses
  transactions over deterministic block documents. The precheck against busy
  intervals below exists only for friendlier errors and blocked times. The
  store's claim is the real referee.

`now` is always injected (never read deep inside), so tests are deterministic.
"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

from django.conf import settings
from django.utils import timezone

from catalog.selectors import get_active_service, get_service_any
from data import get_store
from data.errors import (
    BookingNotFound,
    DuplicateReference,
    HoldExpiredError,
    HoldNotFound,
    SlotConflict,
    StatusConflict,
)
from data.records import OCCUPYING_STATUSES, BlockedTime, Booking, Hold, Service

from . import availability
from .exceptions import HoldExpired, InvalidTransition, NotFound, SlotTaken, ValidationError
from .refs import check_access_key, new_reference, normalise_reference

logger = logging.getLogger("minaminks")

MAX_SUMMARY_DAYS = 31
REFERENCE_ATTEMPTS = 6

# Allowed status transitions (set_status). completed -> confirmed exists only for "Undo".
TRANSITIONS: dict[str, set[str]] = {
    "confirmed": {"pending", "completed"},
    "completed": {"confirmed"},
    "no_show": {"pending", "confirmed"},
    "cancelled": {"pending", "confirmed"},
}


@dataclass(frozen=True)
class ClientDetails:
    name: str
    phone: str  # already normalised to E.164
    email: str = ""
    notes: str = ""


# --------------------------------------------------------------------- helpers


def _step() -> int:
    return settings.SLOT_STEP_MIN


def local_now(now: datetime) -> datetime:
    return timezone.localtime(now)


def today(now: datetime) -> date:
    return local_now(now).date()


def _minute_of(dt: datetime) -> int:
    return dt.hour * 60 + dt.minute + (1 if dt.second or dt.microsecond else 0)


def _earliest_start(day: date, now: datetime, notice_min: int) -> int:
    """
    Earliest bookable minute on `day` given minimum notice. 24*60 means nothing on
    that day is bookable (it's in the past or inside the notice period).
    """
    earliest = local_now(now) + timedelta(minutes=notice_min)
    if day < earliest.date():
        return 24 * 60
    if day == earliest.date():
        return _minute_of(earliest)
    return 0


def _hours_for(day: date) -> tuple[int, int] | None:
    hours = get_store().get_opening_hours().get(day.weekday())
    return (hours.open_min, hours.close_min) if hours else None


def _end_min(service_duration: int, start_min: int) -> int:
    """I5: end = start + duration + buffer, computed here and never accepted from a client."""
    return start_min + service_duration + settings.BUFFER_MIN


def _busy_by_date(
    date_from: date,
    date_to: date,
    now: datetime,
    *,
    exclude_hold: str | None = None,
    exclude_booking: str | None = None,
) -> dict[date, list[tuple[int, int]]]:
    store = get_store()
    busy: dict[date, list[tuple[int, int]]] = {}
    for b in store.list_bookings(date_from, date_to, statuses=OCCUPYING_STATUSES):
        if b.reference != exclude_booking:
            busy.setdefault(b.date, []).append((b.start_min, b.end_min))
    for h in store.list_holds(date_from, date_to):
        if h.token != exclude_hold and not h.is_expired(now):
            busy.setdefault(h.date, []).append((h.start_min, h.end_min))
    for bt in store.list_blocked_times(date_from, date_to):
        busy.setdefault(bt.date, []).append((bt.start_min, bt.end_min))
    return busy


def _slots_for(
    duration_min: int,
    day: date,
    now: datetime,
    busy: list[tuple[int, int]],
    notice_min: int,
) -> list[availability.Slot] | None:
    hours = _hours_for(day)
    if hours is None:
        return None
    return availability.generate_slots(
        open_min=hours[0],
        close_min=hours[1],
        duration_min=duration_min,
        buffer_min=settings.BUFFER_MIN,
        step_min=_step(),
        busy=busy,
        earliest_start_min=_earliest_start(day, now, notice_min),
    )


def _check_horizon(day: date, now: datetime) -> None:
    if day > today(now) + timedelta(days=settings.BOOKING_HORIZON_DAYS):
        raise ValidationError(
            "That date is too far ahead to book.",
            fields={"date": f"Bookings open up to {settings.BOOKING_HORIZON_DAYS} days ahead."},
        )


def _slot_dict(day: date, slot: availability.Slot) -> dict[str, Any]:
    return {"date": day.isoformat(), "start_min": slot["start_min"], "label": slot["label"]}


def _alternatives(
    duration_min: int,
    day: date,
    target_start: int,
    now: datetime,
    *,
    notice_min: int | None = None,
    exclude_booking: str | None = None,
    n: int = 3,
) -> list[dict[str, Any]]:
    """Nearest open times on the same day; if fewer than n, the earliest on the following days."""
    notice = settings.BOOKING_MIN_NOTICE_MIN if notice_min is None else notice_min
    horizon_end = today(now) + timedelta(days=settings.BOOKING_HORIZON_DAYS)
    last = min(day + timedelta(days=7), horizon_end)
    if last < day:
        return []
    busy = _busy_by_date(day, last, now, exclude_booking=exclude_booking)
    result: list[dict[str, Any]] = []
    slots = _slots_for(duration_min, day, now, busy.get(day, []), notice) or []
    result += [_slot_dict(day, s) for s in availability.nearest_alternatives(slots, target_start, n)]
    cursor = day + timedelta(days=1)
    while len(result) < n and cursor <= last:
        day_slots = _slots_for(duration_min, cursor, now, busy.get(cursor, []), notice) or []
        for s in day_slots:
            if s["status"] == availability.AVAILABLE and len(result) < n:
                result.append(_slot_dict(cursor, s))
        cursor += timedelta(days=1)
    return result


def _validate_start(
    service: Service, day: date, start_min: int, now: datetime, *, notice_min: int
) -> tuple[int, int]:
    """Returns (open, close). Raises ValidationError for bad starts (I7, hours, notice)."""
    if not isinstance(start_min, int) or start_min < 0 or start_min % _step() != 0:
        raise ValidationError("Please pick a time from the timetable.", fields={"start_min": "Invalid start time."})
    hours = _hours_for(day)
    if hours is None:
        raise ValidationError("The studio is closed that day.", fields={"date": "Closed."})
    open_min, close_min = hours
    if start_min < open_min or start_min + service.duration_min > close_min:
        raise ValidationError(
            "That time is outside studio hours.", fields={"start_min": "Outside opening hours."}
        )
    if start_min < _earliest_start(day, now, notice_min):
        raise ValidationError("That time is too soon to book.", fields={"start_min": "Too soon."})
    return hours


# ----------------------------------------------------------------- public API


def purge_expired_holds(now: datetime) -> int:
    """Lazy cleanup, run at the start of availability/hold/booking requests (ADR-004)."""
    count = get_store().purge_expired_holds(now)
    if count:
        logger.info("holds expired: %d purged", count)
    return count


def get_availability(
    service: Service,
    day: date,
    now: datetime,
    *,
    exclude_hold: str | None = None,
    exclude_booking: str | None = None,
    notice_min: int | None = None,
) -> dict[str, Any]:
    """
    Slots for one service and day, including TAKEN and TOO_SOON ones.
    `exclude_hold` lets a client's own hold not block itself; `exclude_booking`
    does the same for a booking being rescheduled.
    """
    _check_horizon(day, now)
    notice = settings.BOOKING_MIN_NOTICE_MIN if notice_min is None else notice_min
    busy = _busy_by_date(day, day, now, exclude_hold=exclude_hold, exclude_booking=exclude_booking)
    slots = _slots_for(service.duration_min, day, now, busy.get(day, []), notice)
    return {
        "date": day.isoformat(),
        "service": service.slug,
        "duration_min": service.duration_min,
        "buffer_min": settings.BUFFER_MIN,
        "closed": slots is None,
        "slots": slots or [],
    }


def get_availability_summary(service: Service, start: date, days: int, now: datetime) -> list[dict[str, Any]]:
    """Per-day open counts for the date strip, from 3 store queries in total."""
    days = max(1, min(days, MAX_SUMMARY_DAYS))
    end = start + timedelta(days=days - 1)
    busy = _busy_by_date(start, end, now)
    horizon_end = today(now) + timedelta(days=settings.BOOKING_HORIZON_DAYS)
    out = []
    for i in range(days):
        day = start + timedelta(days=i)
        if day > horizon_end:
            out.append({"date": day.isoformat(), "closed": False, "open_count": 0, "beyond_horizon": True})
            continue
        slots = _slots_for(service.duration_min, day, now, busy.get(day, []), settings.BOOKING_MIN_NOTICE_MIN)
        out.append(
            {
                "date": day.isoformat(),
                "closed": slots is None,
                "open_count": availability.count_available(slots or []),
            }
        )
    return out


def create_hold(service: Service, day: date, start_min: int, now: datetime) -> Hold:
    """
    ATOMIC (via the store). Reserve [start, start + duration + buffer) for HOLD_TTL_SECONDS.
    Raises ValidationError, SlotTaken (with alternatives).
    """
    purge_expired_holds(now)
    if not service.is_active:
        raise NotFound("We couldn't find that service.")
    _check_horizon(day, now)
    _validate_start(service, day, start_min, now, notice_min=settings.BOOKING_MIN_NOTICE_MIN)
    end_min = _end_min(service.duration_min, start_min)

    busy = _busy_by_date(day, day, now).get(day, [])
    if any(availability.overlaps(start_min, end_min, b0, b1) for b0, b1 in busy):
        logger.info("conflict: hold precheck %s %s blocks %d-%d", service.slug, day, start_min, end_min)
        raise SlotTaken(_alternatives(service.duration_min, day, start_min, now))

    hold = Hold(
        token=uuid.uuid4().hex,
        service_slug=service.slug,
        date=day,
        start_min=start_min,
        end_min=end_min,
        expires_at=now + timedelta(seconds=settings.HOLD_TTL_SECONDS),
        created_at=now,
    )
    try:
        get_store().insert_hold(hold, availability.blocks_for(start_min, end_min, _step()))
    except SlotConflict as exc:
        logger.info("conflict: hold %s %s blocks %s", service.slug, day, exc.blocks)
        raise SlotTaken(_alternatives(service.duration_min, day, start_min, now))
    logger.info("hold created %s %s %s-%s", service.slug, day, availability.to_label(start_min), availability.to_label(end_min))
    return hold


def release_hold(token: str) -> None:
    if not token or not get_store().delete_hold(token):
        raise NotFound("That hold has already ended.")


def confirm_booking(token: str, client: ClientDetails, now: datetime, *, policy_accepted: bool) -> tuple[Booking, bool]:
    """
    ATOMIC. Hold -> Booking. Idempotent per hold token: confirming twice returns the
    first booking with created=False. Raises ValidationError, HoldExpired, SlotTaken.
    """
    fields = validate_client(client)
    if not policy_accepted:
        fields["policy_accepted"] = "Please agree to the studio policies to continue."
    if fields:
        raise ValidationError("Please check your details.", fields=fields)

    store = get_store()
    purge_expired_holds(now)
    hold = store.get_hold(token) if token else None
    if hold is None:
        existing = store.find_booking_by_hold_token(token) if token else None
        if existing is not None:
            return existing, False
        raise HoldExpired()

    service = get_service_any(hold.service_slug)
    if service is None:
        raise NotFound("We couldn't find that service.")
    blocks = availability.blocks_for(hold.start_min, hold.end_min, _step())

    for _ in range(REFERENCE_ATTEMPTS):
        booking = Booking(
            reference=new_reference(),
            service_slug=service.slug,
            service_name=service.name,
            price_ghs=service.price_ghs,
            duration_min=service.duration_min,
            date=hold.date,
            start_min=hold.start_min,
            end_min=hold.end_min,
            client_name=client.name,
            client_phone=client.phone,
            client_email=client.email,
            notes=client.notes,
            status="confirmed",
            deposit_paid=True,  # simulated
            hold_token=hold.token,
            created_at=now,
            updated_at=now,
        )
        try:
            result, created = store.confirm_hold(token, booking, blocks, now)
        except DuplicateReference:
            continue
        except (HoldNotFound, HoldExpiredError):
            raise HoldExpired()
        except SlotConflict as exc:
            logger.info("conflict: confirm %s blocks %s", hold.date, exc.blocks)
            raise SlotTaken(_alternatives(service.duration_min, hold.date, hold.start_min, now))
        if created:
            logger.info("booking confirmed %s %s %s", result.reference, result.service_slug, result.date)
        return result, created
    raise RuntimeError("could not allocate a unique booking reference")


def validate_client(client: ClientDetails) -> dict[str, str]:
    fields: dict[str, str] = {}
    if not (2 <= len(client.name.strip()) <= 60):
        fields["name"] = "Please add your name so Mina knows who's coming."
    if not client.phone:
        fields["phone"] = "That number doesn't look right. Try 024 123 4567 or +233 24 123 4567."
    if client.email and ("@" not in client.email or len(client.email) > 254):
        fields["email"] = "That email doesn't look right."
    if len(client.notes) > 500:
        fields["notes"] = "Please keep notes under 500 characters."
    return fields


def get_booking(reference: str) -> Booking:
    booking = get_store().get_booking(normalise_reference(reference))
    if booking is None:
        raise NotFound("We couldn't find that booking.")
    return booking


def lookup_booking(reference: str, *, phone: str | None = None, key: str | None = None) -> Booking:
    """Client lookup: needs the reference AND (phone or a signed access key). Same 404 either way."""
    ref = normalise_reference(reference)
    booking = get_store().get_booking(ref)
    if booking is None:
        raise NotFound("We couldn't find a booking with those details.")
    if key and check_access_key(ref, key):
        return booking
    if phone and phone == booking.client_phone:
        return booking
    raise NotFound("We couldn't find a booking with those details.")


def cancel_booking(reference: str, by: str, now: datetime) -> Booking:
    """Cancel and free the blocks. Cancelling an already-cancelled booking is a no-op."""
    booking = get_booking(reference)
    if booking.status in ("cancelled", "no_show"):
        return booking
    try:
        updated = get_store().update_booking_status(
            booking.reference, "cancelled", TRANSITIONS["cancelled"], release_blocks=True, now=now
        )
    except StatusConflict as exc:
        raise InvalidTransition(f"A {exc.current.replace('_', '-')} booking can't be cancelled.")
    logger.info("booking cancelled %s by %s", updated.reference, by)
    return updated


def set_status(reference: str, status: str, now: datetime) -> Booking:
    """Completed / no-show / cancelled / confirmed (undo). Raises InvalidTransition."""
    if status not in TRANSITIONS:
        raise InvalidTransition("Unknown status.")
    if status == "cancelled":
        return cancel_booking(reference, "studio", now)
    booking = get_booking(reference)
    try:
        updated = get_store().update_booking_status(
            booking.reference,
            status,
            TRANSITIONS[status],
            release_blocks=status not in OCCUPYING_STATUSES,
            now=now,
        )
    except StatusConflict as exc:
        raise InvalidTransition(f"Can't change a {exc.current.replace('_', '-')} booking to {status.replace('_', '-')}.")
    logger.info("booking %s -> %s", updated.reference, status)
    return updated


def reschedule_booking(reference: str, day: date, start_min: int, now: datetime) -> Booking:
    """
    ATOMIC swap of slot blocks (via store.move_booking). Used by the studio, so the
    minimum notice doesn't apply, but the time can't be in the past.
    Raises InvalidTransition, ValidationError, SlotTaken.
    """
    purge_expired_holds(now)
    booking = get_booking(reference)
    if booking.status not in ("pending", "confirmed"):
        raise InvalidTransition("Only upcoming bookings can be rescheduled.")
    service = get_service_any(booking.service_slug)
    if service is None:
        raise NotFound("We couldn't find that service.")
    _check_horizon(day, now)
    _validate_start(service, day, start_min, now, notice_min=0)
    end_min = _end_min(booking.duration_min, start_min)

    busy = _busy_by_date(day, day, now, exclude_booking=booking.reference).get(day, [])
    alts = lambda: _alternatives(  # noqa: E731
        booking.duration_min, day, start_min, now, notice_min=0, exclude_booking=booking.reference
    )
    if any(availability.overlaps(start_min, end_min, b0, b1) for b0, b1 in busy):
        raise SlotTaken(alts())
    try:
        updated = get_store().move_booking(
            booking.reference, day, start_min, end_min, availability.blocks_for(start_min, end_min, _step()), now
        )
    except SlotConflict:
        logger.info("conflict: reschedule %s", booking.reference)
        raise SlotTaken(alts())
    except BookingNotFound:
        raise NotFound("We couldn't find that booking.")
    logger.info("booking rescheduled %s -> %s %s", updated.reference, day, availability.to_label(start_min))
    return updated


def add_blocked_time(day: date, start_min: int, end_min: int, reason: str, now: datetime) -> BlockedTime:
    step = _step()
    fields: dict[str, str] = {}
    if start_min % step or end_min % step or not (0 <= start_min < end_min <= 24 * 60):
        fields["time"] = "Pick a start and end on the 15-minute grid."
    if day < today(now):
        fields["date"] = "That date has passed."
    if fields:
        raise ValidationError("Please check the blocked time.", fields=fields)
    blocked = BlockedTime(
        id=uuid.uuid4().hex[:12], date=day, start_min=start_min, end_min=end_min, reason=reason.strip()[:80]
    )
    get_store().create_blocked_time(blocked)
    logger.info("blocked time added %s %s-%s", day, availability.to_label(start_min), availability.to_label(end_min))
    return blocked


def remove_blocked_time(blocked_id: str) -> None:
    if not get_store().delete_blocked_time(blocked_id):
        raise NotFound("That blocked time no longer exists.")


def resolve_service(slug: str) -> Service:
    service = get_active_service(slug or "")
    if service is None:
        raise NotFound("We couldn't find that service.")
    return service


def parse_date(raw: str | None, field: str = "date") -> date:
    try:
        return date.fromisoformat((raw or "").strip())
    except ValueError:
        raise ValidationError("Please pick a valid date.", fields={field: "Use YYYY-MM-DD."})
