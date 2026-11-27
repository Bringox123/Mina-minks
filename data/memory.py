"""
In-memory Store. Thread-safe, single process, data lost on restart.

This is the reference implementation of the contract in data/base.py. Its
behaviour is what FirestoreStore must reproduce. One re-entrant lock makes
every public method behave like a serialisable transaction: validate
everything first, then mutate. So a failed call never leaves partial
writes (the same "all or nothing" a Firestore transaction gives).

`_blocks` plays the role of the SlotBlock table / `slotBlocks` collection:
the dict key (date, block_start_min) can hold only one owner. That's the
in-memory equivalent of the unique constraint (I1). The ("hold"|"booking", id)
value is the "exactly one owner" rule (I2).
"""
from __future__ import annotations

import threading
from collections.abc import Iterable
from dataclasses import replace
from datetime import date, datetime

from .base import Store
from .errors import (
    BookingNotFound,
    DuplicateReference,
    HoldExpiredError,
    HoldNotFound,
    SlotConflict,
    StatusConflict,
)
from .records import BlockedTime, Booking, Hold, Look, OpeningHours, SeedData, Service

BlockKey = tuple[date, int]
Owner = tuple[str, str]  # ("hold", token) | ("booking", reference)


class MemoryStore(Store):
    def __init__(self, seed: SeedData | None = None) -> None:
        self._lock = threading.RLock()
        self._services: dict[str, Service] = {}
        self._looks: dict[str, Look] = {}
        self._hours: dict[int, OpeningHours] = {}
        self._blocked: dict[str, BlockedTime] = {}
        self._holds: dict[str, Hold] = {}
        self._bookings: dict[str, Booking] = {}
        self._confirmations: dict[str, str] = {}  # hold token -> booking reference
        self._blocks: dict[BlockKey, Owner] = {}
        if seed is not None:
            self.reset(seed)

    # ------------------------------------------------------------------ catalog

    def list_services(self, include_inactive: bool = False) -> list[Service]:
        with self._lock:
            items = [s for s in self._services.values() if include_inactive or s.is_active]
        return sorted(items, key=lambda s: (s.sort_order, s.name))

    def get_service(self, slug: str) -> Service | None:
        with self._lock:
            return self._services.get(slug)

    def list_looks(self, style: str | None = None) -> list[Look]:
        with self._lock:
            items = [l for l in self._looks.values() if style is None or l.style == style]
        return sorted(items, key=lambda l: (l.sort_order, l.id))

    # ----------------------------------------------------------------- schedule

    def get_opening_hours(self) -> dict[int, OpeningHours]:
        with self._lock:
            return dict(self._hours)

    def list_blocked_times(self, date_from: date, date_to: date) -> list[BlockedTime]:
        with self._lock:
            items = [b for b in self._blocked.values() if date_from <= b.date <= date_to]
        return sorted(items, key=lambda b: (b.date, b.start_min))

    def create_blocked_time(self, blocked: BlockedTime) -> BlockedTime:
        with self._lock:
            self._blocked[blocked.id] = blocked
            return blocked

    def delete_blocked_time(self, blocked_id: str) -> bool:
        with self._lock:
            return self._blocked.pop(blocked_id, None) is not None

    # -------------------------------------------------------------------- holds

    def get_hold(self, token: str) -> Hold | None:
        with self._lock:
            return self._holds.get(token)

    def list_holds(self, date_from: date, date_to: date) -> list[Hold]:
        with self._lock:
            items = [h for h in self._holds.values() if date_from <= h.date <= date_to]
        return sorted(items, key=lambda h: (h.date, h.start_min))

    def insert_hold(self, hold: Hold, blocks: list[int]) -> Hold:
        with self._lock:
            self._assert_free(hold.date, blocks, allow_owner=None)
            self._holds[hold.token] = hold
            self._claim(hold.date, blocks, ("hold", hold.token))
            return hold

    def delete_hold(self, token: str) -> bool:
        with self._lock:
            hold = self._holds.pop(token, None)
            if hold is None:
                return False
            self._release(("hold", token))
            return True

    def purge_expired_holds(self, now: datetime) -> int:
        with self._lock:
            expired = [t for t, h in self._holds.items() if h.is_expired(now)]
            for token in expired:
                self.delete_hold(token)
            return len(expired)

    # ----------------------------------------------------------------- bookings

    def get_booking(self, reference: str) -> Booking | None:
        with self._lock:
            return self._bookings.get(reference)

    def find_booking_by_hold_token(self, token: str) -> Booking | None:
        with self._lock:
            ref = self._confirmations.get(token)
            return self._bookings.get(ref) if ref else None

    def list_bookings(
        self, date_from: date, date_to: date, statuses: Iterable[str] | None = None
    ) -> list[Booking]:
        wanted = set(statuses) if statuses is not None else None
        with self._lock:
            items = [
                b
                for b in self._bookings.values()
                if date_from <= b.date <= date_to and (wanted is None or b.status in wanted)
            ]
        return sorted(items, key=lambda b: (b.date, b.start_min))

    def confirm_hold(self, token: str, booking: Booking, blocks: list[int], now: datetime) -> tuple[Booking, bool]:
        with self._lock:
            existing_ref = self._confirmations.get(token)
            if existing_ref is not None:
                return self._bookings[existing_ref], False
            hold = self._holds.get(token)
            if hold is None:
                raise HoldNotFound(token)
            if hold.is_expired(now):
                self.delete_hold(token)
                raise HoldExpiredError(token)
            # Validate everything before mutating, so a failure leaves no trace.
            self._assert_free(booking.date, blocks, allow_owner=("hold", token))
            if booking.reference in self._bookings:
                raise DuplicateReference(booking.reference)
            self._release(("hold", token))
            del self._holds[token]
            self._bookings[booking.reference] = booking
            self._claim(booking.date, blocks, ("booking", booking.reference))
            self._confirmations[token] = booking.reference
            return booking, True

    def update_booking_status(
        self,
        reference: str,
        status: str,
        allowed_from: Iterable[str],
        release_blocks: bool,
        now: datetime,
    ) -> Booking:
        with self._lock:
            current = self._bookings.get(reference)
            if current is None:
                raise BookingNotFound(reference)
            if current.status not in set(allowed_from):
                raise StatusConflict(current.status)
            updated = replace(current, status=status, updated_at=now)
            self._bookings[reference] = updated
            if release_blocks:
                self._release(("booking", reference))
            return updated

    def move_booking(
        self, reference: str, new_date: date, start_min: int, end_min: int, blocks: list[int], now: datetime
    ) -> Booking:
        with self._lock:
            current = self._bookings.get(reference)
            if current is None:
                raise BookingNotFound(reference)
            owner: Owner = ("booking", reference)
            self._assert_free(new_date, blocks, allow_owner=owner)
            self._release(owner)
            updated = replace(current, date=new_date, start_min=start_min, end_min=end_min, updated_at=now)
            self._bookings[reference] = updated
            self._claim(new_date, blocks, owner)
            return updated

    # -------------------------------------------------------------- maintenance

    def reset(self, seed: SeedData) -> None:
        with self._lock:
            self._services = {s.slug: s for s in seed.services}
            self._looks = {l.id: l for l in seed.looks}
            self._hours = {h.weekday: h for h in seed.hours}
            self._blocked.clear()
            self._holds.clear()
            self._bookings.clear()
            self._confirmations.clear()
            self._blocks.clear()

    def health(self) -> str:
        return "ok"

    # ---------------------------------------------------------------- internals

    def _assert_free(self, day: date, blocks: list[int], allow_owner: Owner | None) -> None:
        taken = [b for b in blocks if self._blocks.get((day, b)) not in (None, allow_owner)]
        if taken:
            raise SlotConflict(taken)

    def _claim(self, day: date, blocks: list[int], owner: Owner) -> None:
        for b in blocks:
            self._blocks[(day, b)] = owner

    def _release(self, owner: Owner) -> None:
        for key in [k for k, v in self._blocks.items() if v == owner]:
            del self._blocks[key]

    # Test/debug helper (not part of the Store contract).
    def blocks_snapshot(self) -> dict[BlockKey, Owner]:
        with self._lock:
            return dict(self._blocks)
