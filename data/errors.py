"""
Persistence-level errors. Store implementations raise exactly these; the
booking services translate them into domain/API errors.
"""
from __future__ import annotations


class StoreError(Exception):
    """Base class for all store errors."""


class SlotConflict(StoreError):
    """
    At least one requested slot block is already occupied (invariant I1).
    Raised by insert_hold / confirm_hold / move_booking. The whole write is
    rolled back: nothing from the failed call may remain.
    """

    def __init__(self, blocks: list[int] | None = None) -> None:
        self.blocks = blocks or []
        super().__init__(f"slot blocks already occupied: {self.blocks}")


class HoldNotFound(StoreError):
    """No hold with that token exists (never existed, released, or purged)."""


class HoldExpiredError(StoreError):
    """The hold exists but expires_at <= now. The store deletes it as a side effect."""


class BookingNotFound(StoreError):
    """No booking with that reference."""


class DuplicateReference(StoreError):
    """A booking with that reference already exists (I6). The caller retries with a new one."""


class StatusConflict(StoreError):
    """The booking's current status is not one of the allowed `from` statuses."""

    def __init__(self, current: str) -> None:
        self.current = current
        super().__init__(f"booking is {current}")
