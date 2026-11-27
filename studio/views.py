"""
Mina's dashboard (IMPLEMENTATION §11, DESIGN §14). Every change goes through
booking.services, so the no-overlap guarantee also holds for Mina's edits
(ARCH §4.2). This module never writes to the store directly.
"""
from __future__ import annotations

import dataclasses
from datetime import date, timedelta
from decimal import Decimal
from typing import Any

from django.conf import settings
from django.http import HttpRequest, HttpResponse, JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.http import require_http_methods

from booking import services
from booking.availability import TAKEN, to_label
from booking.refs import access_key
from booking.serializers import booking_studio
from catalog.selectors import get_service_any
from catalog.serializers import money
from core.errors import BadRequest
from core.http import api_view, parse_json
from data import get_store
from data.records import OCCUPYING_STATUSES, Booking

from . import auth

PX_PER_MIN = 1.1
DEFAULT_DAY = (9 * 60, 18 * 60)


def _aftercare_url(request: HttpRequest, booking: Booking) -> str:
    return request.build_absolute_uri("/") + f"#/aftercare/{booking.reference}?key={access_key(booking.reference)}"


# ---------------------------------------------------------------------- auth


@require_http_methods(["GET", "POST"])
def login(request: HttpRequest) -> HttpResponse:
    next_url = request.POST.get("next") or request.GET.get("next") or "/studio/"
    if not url_has_allowed_host_and_scheme(next_url, allowed_hosts={request.get_host()}):
        next_url = "/studio/"
    error = ""
    if request.method == "POST" and settings.STUDIO_AUTH_BACKEND == "dev":
        if auth.login_dev(request, request.POST.get("password", "")):
            return redirect(next_url)
        error = "That password isn't right."
    return render(
        request,
        "studio/login.html",
        {
            "backend": settings.STUDIO_AUTH_BACKEND,
            "dev_enabled": bool(settings.STUDIO_PASSWORD),
            "error": error,
            "next": next_url,
            "firebase": {"api_key": settings.FIREBASE_WEB_API_KEY, "auth_domain": settings.FIREBASE_AUTH_DOMAIN,
                         "project_id": settings.FIREBASE_PROJECT_ID},
        },
    )


@api_view("POST")
def session(request: HttpRequest) -> JsonResponse:
    """Firebase mode: exchange a Firebase ID token for a studio session."""
    body = parse_json(request)
    if not auth.login_firebase(request, str(body.get("id_token", ""))):
        return JsonResponse({"error": {"code": "AUTH_REQUIRED", "message": "That account can't use the studio."}}, status=401)
    return JsonResponse({"ok": True})


@require_http_methods(["POST"])
def logout(request: HttpRequest) -> HttpResponse:
    auth.logout(request)
    return redirect("/studio/login/")


# ------------------------------------------------------------------ day view


def _stats(day: date, bookings: list[Booking]) -> dict[str, Any]:
    live = [b for b in bookings if b.status in OCCUPYING_STATUSES]
    expected = sum((b.price_ghs or Decimal(0)) for b in live)
    # Refills due this week: full sets whose 14-21 day window overlaps [day, day + 6].
    window_from, window_to = day - timedelta(days=21), day + timedelta(days=6 - 14)
    past = get_store().list_bookings(window_from, window_to, statuses={"confirmed", "completed"})
    refills_due = 0
    for b in past:
        service = get_service_any(b.service_slug)
        if service and not service.is_refill and service.category not in ("Removal", "Consult"):
            refills_due += 1
    return {"count": len(live), "expected": f"{expected:,.0f}", "refills_due": refills_due}


@auth.staff_required
def day_view(request: HttpRequest) -> HttpResponse:
    now = timezone.now()
    today = services.today(now)
    try:
        day = date.fromisoformat(request.GET.get("date", "")) if request.GET.get("date") else today
    except ValueError:
        day = today
    store = get_store()
    hours = store.get_opening_hours().get(day.weekday())
    open_min, close_min = (hours.open_min, hours.close_min) if hours else DEFAULT_DAY
    bookings = store.list_bookings(day, day)
    blocked = store.list_blocked_times(day, day)

    rows = []
    for b in bookings:
        service = get_service_any(b.service_slug)
        rows.append(
            {
                "booking": b,
                "category": (service.category if service else "other").lower(),
                "top": max(0, b.start_min - open_min),
                "len": b.duration_min,
                "buffer": b.end_min - b.service_end_min,
                "label": f"{to_label(b.start_min)}–{to_label(b.service_end_min)}",
                "status_label": b.status.replace("_", "-").capitalize(),
                "on_timeline": b.status in OCCUPYING_STATUSES,
            }
        )
    timeline = [r for r in rows if r["on_timeline"]]
    blocks = [
        {"blocked": bt, "top": max(0, bt.start_min - open_min), "len": bt.end_min - bt.start_min,
         "label": f"{to_label(bt.start_min)}–{to_label(bt.end_min)}"}
        for bt in blocked
    ]
    hour_marks = [{"label": to_label(m), "top": m - open_min} for m in range(open_min, close_min + 1, 60)]

    context = {
        "day": day,
        "today": today,
        "is_today": day == today,
        "prev": (day - timedelta(days=1)).isoformat(),
        "next": (day + timedelta(days=1)).isoformat(),
        "closed": hours is None,
        "open_label": to_label(open_min),
        "close_label": to_label(close_min),
        "open_min": open_min,
        "close_min": close_min,
        "span": close_min - open_min,
        "px_per_min": PX_PER_MIN,
        "hour_marks": hour_marks,
        "timeline": timeline,
        "blocks": blocks,
        "rows": rows,
        "stats": _stats(day, bookings),
        "user": auth.current_user(request),
        "studio_data": {
            "date": day.isoformat(),
            "open_min": open_min,
            "close_min": close_min,
            "step": settings.SLOT_STEP_MIN,
            "bookings": [booking_studio(b, now) | {"aftercare_url": _aftercare_url(request, b)} for b in bookings],
            "blocked": [
                {"id": bt.id, "date": bt.date.isoformat(), "start_min": bt.start_min, "end_min": bt.end_min, "reason": bt.reason}
                for bt in blocked
            ],
        },
    }
    return render(request, "studio/day.html", context)


# ------------------------------------------------------------------ JSON API


@api_view("POST")
@auth.staff_required_api
def booking_status(request: HttpRequest, reference: str) -> JsonResponse:
    now = timezone.now()
    status = str(parse_json(request).get("status", ""))
    previous = services.get_booking(reference).status
    booking = services.set_status(reference, status, now)
    return JsonResponse(
        {
            "booking": booking_studio(booking, now),
            "previous_status": previous,
            "aftercare_url": _aftercare_url(request, booking),
            "whatsapp_url": _whatsapp_aftercare(request, booking),
        }
    )


def _whatsapp_aftercare(request: HttpRequest, booking: Booking) -> str:
    from urllib.parse import quote

    phone = booking.client_phone.lstrip("+")
    first = booking.client_name.split(" ")[0] if booking.client_name else ""
    text = f"Hi {first}, thank you for coming in! Here's your aftercare and refill guide: {_aftercare_url(request, booking)}"
    return f"https://wa.me/{phone}?text={quote(text)}"


@api_view("POST")
@auth.staff_required_api
def booking_reschedule(request: HttpRequest, reference: str) -> JsonResponse:
    now = timezone.now()
    body = parse_json(request)
    day = services.parse_date(body.get("date"))
    start_min = body.get("start_min")
    if isinstance(start_min, bool) or not isinstance(start_min, int):
        raise BadRequest("Pick a time.", fields={"start_min": "Must be an integer."})
    booking = services.reschedule_booking(reference, day, start_min, now)
    return JsonResponse({"booking": booking_studio(booking, now)})


@api_view("GET")
@auth.staff_required_api
def booking_availability(request: HttpRequest, reference: str) -> JsonResponse:
    """Provider-mode availability for rescheduling: excludes this booking, no minimum notice, names on taken slots."""
    now = timezone.now()
    booking = services.get_booking(reference)
    service = get_service_any(booking.service_slug)
    if service is None:
        raise BadRequest("This booking's service no longer exists.")
    service = dataclasses.replace(service, duration_min=booking.duration_min, is_active=True)
    day = services.parse_date(request.GET.get("date"))
    data = services.get_availability(service, day, now, exclude_booking=booking.reference, notice_min=0)
    others = [b for b in get_store().list_bookings(day, day, statuses=OCCUPYING_STATUSES) if b.reference != booking.reference]
    for slot in data["slots"]:
        if slot["status"] == TAKEN:
            holder = next((b for b in others if b.start_min <= slot["start_min"] < b.end_min), None)
            if holder:
                slot["client_name"] = holder.client_name
    return JsonResponse(data)


@api_view("POST")
@auth.staff_required_api
def blocks(request: HttpRequest) -> JsonResponse:
    now = timezone.now()
    body = parse_json(request)
    day = services.parse_date(body.get("date"))
    try:
        start_min, end_min = int(body.get("start_min")), int(body.get("end_min"))
    except (TypeError, ValueError):
        raise BadRequest("Pick a start and end time.", fields={"time": "Required."})
    blocked = services.add_blocked_time(day, start_min, end_min, str(body.get("reason", "")), now)
    return JsonResponse({"blocked": {"id": blocked.id, "date": blocked.date.isoformat(),
                                     "start_min": blocked.start_min, "end_min": blocked.end_min,
                                     "reason": blocked.reason}}, status=201)


@api_view("DELETE")
@auth.staff_required_api
def block_detail(request: HttpRequest, blocked_id: str) -> HttpResponse:
    services.remove_blocked_time(blocked_id)
    return HttpResponse(status=204)
