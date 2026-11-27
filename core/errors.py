"""
Base class for errors that map onto the API error envelope (ARCHITECTURE §10.3).

Domain modules (e.g. booking/exceptions.py) subclass ApiError so that
core.http.api_view can turn them into JSON without core importing them.
"""
from __future__ import annotations

from typing import Any


class ApiError(Exception):
    status: int = 400
    code: str = "VALIDATION_ERROR"
    default_message: str = "Please check the details and try again."

    def __init__(self, message: str | None = None, **extra: Any) -> None:
        self.message = message or self.default_message
        self.extra = extra
        super().__init__(self.message)


class BadRequest(ApiError):
    """Invalid input. Pass `fields={"name": "..."}` for per-field errors."""


class NotFoundError(ApiError):
    status = 404
    code = "NOT_FOUND"
    default_message = "We couldn't find that."


class RateLimited(ApiError):
    status = 429
    code = "RATE_LIMITED"
    default_message = "That's a lot of questions at once. Give it a minute and try again."


class AuthRequired(ApiError):
    status = 401
    code = "AUTH_REQUIRED"
    default_message = "Please sign in to the studio first."
