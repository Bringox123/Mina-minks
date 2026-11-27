"""Shared JSON helpers: the error envelope, body parsing and the api_view decorator."""
from __future__ import annotations

import json
import logging
from functools import wraps
from typing import Any, Callable

from django.http import HttpRequest, HttpResponse, JsonResponse

from .errors import ApiError, BadRequest

logger = logging.getLogger("minaminks")

GENERIC_ERROR = "Something went wrong on our side. Please try again."


def json_error(code: str, message: str, status: int, **extra: Any) -> JsonResponse:
    """Build `{"error": {"code", "message", ...extra}}` (ARCHITECTURE §10.3)."""
    body: dict[str, Any] = {"code": code, "message": message}
    body.update({k: v for k, v in extra.items() if v is not None})
    return JsonResponse({"error": body}, status=status)


def parse_json(request: HttpRequest) -> dict[str, Any]:
    """Decode a JSON object body or raise BadRequest."""
    if not request.body:
        return {}
    try:
        data = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        raise BadRequest("The request body must be valid JSON.")
    if not isinstance(data, dict):
        raise BadRequest("The request body must be a JSON object.")
    return data


def api_view(*methods: str) -> Callable:
    """
    Restrict HTTP methods and translate exceptions into the error envelope.
    Unexpected errors become a generic 500. The trace goes to the server log only.
    """
    allowed = {m.upper() for m in methods}

    def decorator(fn: Callable[..., HttpResponse]) -> Callable[..., HttpResponse]:
        @wraps(fn)
        def wrapper(request: HttpRequest, *args: Any, **kwargs: Any) -> HttpResponse:
            if request.method not in allowed:
                response = json_error("METHOD_NOT_ALLOWED", "That method isn't supported here.", 405)
                response["Allow"] = ", ".join(sorted(allowed))
                return response
            try:
                return fn(request, *args, **kwargs)
            except ApiError as exc:
                return json_error(exc.code, exc.message, exc.status, **exc.extra)
            except Exception:  # noqa: BLE001 - last-resort guard, logged below
                logger.exception("Unhandled error in %s", fn.__name__)
                return json_error("SERVER_ERROR", GENERIC_ERROR, 500)

        return wrapper

    return decorator


def client_ip(request: HttpRequest) -> str:
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "unknown")
