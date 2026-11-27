"""
Booking domain exceptions. They subclass core.errors.ApiError so views map
them to the error envelope automatically (ARCHITECTURE §10.3).
"""
from __future__ import annotations

from typing import Any

from core.errors import ApiError
from core.errors import NotFoundError as _CoreNotFound


class ValidationError(ApiError):
    """400 VALIDATION_ERROR. `fields` maps field name -> message."""

    status = 400
    code = "VALIDATION_ERROR"

    def __init__(self, message: str | None = None, fields: dict[str, str] | None = None) -> None:
        super().__init__(message, fields=fields or None)
        self.fields = fields or {}


class SlotTaken(ApiError):
    """409 SLOT_TAKEN with nearest alternatives."""

    status = 409
    code = "SLOT_TAKEN"
    default_message = "That time was taken a moment ago."

    def __init__(self, alternatives: list[dict[str, Any]] | None = None, message: str | None = None) -> None:
        super().__init__(message, alternatives=alternatives or [])
        self.alternatives = alternatives or []


class HoldExpired(ApiError):
    status = 410
    code = "HOLD_EXPIRED"
    default_message = "Your hold has ended. The time may still be free."


class InvalidTransition(ApiError):
    status = 409
    code = "INVALID_TRANSITION"
    default_message = "That change isn't possible for this booking."


class NotFound(_CoreNotFound):
    pass
