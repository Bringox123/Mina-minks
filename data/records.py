"""
Plain, immutable records that cross the persistence boundary.

Every Store implementation (memory, Firestore) takes and returns these. No
ORM objects, Firestore snapshots or dicts leak upward. See
docs/handoff/FIRESTORE_SCHEMA.md for how each maps to a Firestore document.

Time conventions (ARCHITECTURE §6.3, ADR-005):
- `date` fields are local studio dates (Africa/Accra = UTC+0, no DST).
- `*_min` fields are integer minutes after midnight; intervals are half-open
  [start_min, end_min).
- `datetime` fields are timezone-aware (UTC).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

BOOKING_STATUSES = ("pending", "confirmed", "completed", "cancelled", "no_show")

# Statuses whose bookings still occupy slot blocks (I4: cancelled / no-show occupy none).
OCCUPYING_STATUSES = frozenset({"pending", "confirmed", "completed"})


@dataclass(frozen=True)
class Service:
    slug: str
    name: str
    category: str  # Classic / Hybrid / Textured / Volume / Refill / Removal / Consult
    price_ghs: Decimal | None  # None = "Ask Mina"
    duration_min: int
    description: str = ""
    tagline: str = ""
    intensity: int = 1  # 1-5
    best_for: tuple[str, ...] = ()
    maintenance: str = "medium"  # low / medium / high
    refill_every: str = ""
    is_refill: bool = False
    is_active: bool = True
    image: str = ""  # static path or empty -> illustrated placeholder
    sort_order: int = 0


@dataclass(frozen=True)
class Look:
    id: str
    service_slug: str
    style: str  # classic / hybrid / wet / volume / mega
    caption: str
    alt: str
    image: str = ""
    sort_order: int = 0


@dataclass(frozen=True)
class OpeningHours:
    weekday: int  # Python convention: Monday=0 ... Sunday=6
    open_min: int
    close_min: int


@dataclass(frozen=True)
class BlockedTime:
    id: str
    date: date
    start_min: int
    end_min: int
    reason: str = ""


@dataclass(frozen=True)
class Hold:
    token: str
    service_slug: str
    date: date
    start_min: int
    end_min: int  # includes buffer
    expires_at: datetime
    created_at: datetime

    def is_expired(self, now: datetime) -> bool:
        return self.expires_at <= now


@dataclass(frozen=True)
class Booking:
    reference: str  # e.g. "MM-7K3Q", unique
    service_slug: str
    service_name: str  # snapshot at booking time
    price_ghs: Decimal | None  # snapshot at booking time
    duration_min: int  # snapshot at booking time (service only, no buffer)
    date: date
    start_min: int
    end_min: int  # start + duration + buffer (I5)
    client_name: str
    client_phone: str  # E.164
    client_email: str
    notes: str
    status: str  # one of BOOKING_STATUSES
    deposit_paid: bool  # simulated
    hold_token: str  # the hold this booking was confirmed from (idempotency key)
    created_at: datetime
    updated_at: datetime

    @property
    def service_end_min(self) -> int:
        """End of the appointment itself, excluding the cleanup buffer."""
        return self.start_min + self.duration_min

    @property
    def occupies_blocks(self) -> bool:
        return self.status in OCCUPYING_STATUSES


@dataclass(frozen=True)
class SeedData:
    services: tuple[Service, ...]
    looks: tuple[Look, ...]
    hours: tuple[OpeningHours, ...]
