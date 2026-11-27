"""Read-only catalog access, shared by booking and assistant (ARCH §4.1)."""
from __future__ import annotations

from data import get_store
from data.records import Look, OpeningHours, Service


def get_active_menu() -> list[Service]:
    return get_store().list_services()


def get_active_service(slug: str) -> Service | None:
    service = get_store().get_service(slug)
    return service if service and service.is_active else None


def get_service_any(slug: str) -> Service | None:
    """Including inactive. Used for existing bookings whose service was hidden later."""
    return get_store().get_service(slug)


def get_looks(style: str | None = None) -> list[Look]:
    return get_store().list_looks(style)


def get_opening_hours() -> dict[int, OpeningHours]:
    return get_store().get_opening_hours()
