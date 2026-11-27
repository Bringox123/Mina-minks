from __future__ import annotations

from django.conf import settings
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import render
from django.views.decorators.csrf import ensure_csrf_cookie

from data import get_store

from .http import GENERIC_ERROR, json_error


@ensure_csrf_cookie
def index(request: HttpRequest) -> HttpResponse:
    """The SPA shell. Non-secret config reaches JS via data-* attributes (ARCH §12)."""
    context = {
        "config": {
            "poll_seconds": settings.AVAILABILITY_POLL_SECONDS,
            "hold_ttl": settings.HOLD_TTL_SECONDS,
            "slot_step": settings.SLOT_STEP_MIN,
            "buffer": settings.BUFFER_MIN,
            "whatsapp": settings.STUDIO_WHATSAPP,
            "phone": settings.STUDIO_PHONE_DISPLAY,
            "email": settings.STUDIO_EMAIL,
            "debug": "1" if settings.DEBUG else "0",
        }
    }
    return render(request, "index.html", context)


def health(request: HttpRequest) -> JsonResponse:
    """Pre-demo check (ARCH §14): is the store reachable, is an LLM configured?"""
    try:
        db = get_store().health()
    except Exception:  # noqa: BLE001 - health must never raise
        db = "error"
    llm = "configured" if settings.LLM_API_KEY and settings.LLM_MODEL else "missing"
    status = 200 if db == "ok" else 503
    return JsonResponse({"db": db, "backend": settings.DATA_BACKEND, "llm": llm}, status=status)


def csrf_failure(request: HttpRequest, reason: str = "") -> JsonResponse:
    return json_error("CSRF_FAILED", "Your session expired. Refresh the page and try again.", 403)


def not_found(request: HttpRequest, exception: Exception | None = None) -> HttpResponse:
    if request.path.startswith("/api/") or request.path.startswith("/studio/api/"):
        return json_error("NOT_FOUND", "We couldn't find that.", 404)
    return HttpResponse("Not found", status=404, content_type="text/plain")


def server_error(request: HttpRequest) -> HttpResponse:
    if request.path.startswith("/api/") or request.path.startswith("/studio/api/"):
        return json_error("SERVER_ERROR", GENERIC_ERROR, 500)
    return HttpResponse("Server error", status=500, content_type="text/plain")
