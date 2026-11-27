"""Pure date maths for the Return stage (IMPLEMENTATION §12)."""
from __future__ import annotations

from datetime import date, datetime, time, timedelta

from catalog.content import DEFAULT_REFILLS, KEEP_DRY_HOURS, REFILL_FOR, REFILL_WINDOW_DAYS


def appointment_end(day: date, service_end_min: int) -> datetime:
    """Naive local datetime when the appointment itself ends (buffer excluded)."""
    return datetime.combine(day, time()) + timedelta(minutes=service_end_min)


def keep_dry_until(day: date, service_end_min: int) -> datetime:
    """Wed 3 Dec ending 11:45 -> Fri 5 Dec 11:45."""
    return appointment_end(day, service_end_min) + timedelta(hours=KEEP_DRY_HOURS)


def refill_window(day: date) -> tuple[date, date]:
    """3 Dec -> (17 Dec, 24 Dec)."""
    return day + timedelta(days=REFILL_WINDOW_DAYS[0]), day + timedelta(days=REFILL_WINDOW_DAYS[1])


def is_late_for_refill(day: date, today: date) -> bool:
    """Over 3 weeks since the appointment: a full set may be needed."""
    return today > refill_window(day)[1]


def refill_options(service_slug: str) -> tuple[list[str], bool]:
    """(refill slugs, ask_mina). ask_mina=True when the mapping isn't certain (§12.3)."""
    if service_slug in REFILL_FOR:
        return list(REFILL_FOR[service_slug]), False
    return list(DEFAULT_REFILLS), True
