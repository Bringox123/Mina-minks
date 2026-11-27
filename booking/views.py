"""
Client booking API (IMPLEMENTATION §8). Views stay thin: parse, call a service, shape JSON.
`now` is read once per request here and passed down.
"""
from __future__ import annotations

from django.http import HttpRequest, HttpResponse, JsonResponse
from django.utils import timezone

from core.http import api_view, parse_json
from core.phone import normalise_ghana_phone

from . import services
from .exceptions import ValidationError
from .serializers import booking_public, hold_json


@api_view("GET")
def availability(request: HttpRequest) -> JsonResponse:
    now = timezone.now()
    services.purge_expired_holds(now)
    service = services.resolve_service(request.GET.get("service", ""))
    day = services.parse_date(request.GET.get("date"))
    data = services.get_availability(service, day, now, exclude_hold=request.GET.get("hold") or None)
    return JsonResponse(data)


@api_view("GET")
def availability_summary(request: HttpRequest) -> JsonResponse:
    now = timezone.now()
    services.purge_expired_holds(now)
    service = services.resolve_service(request.GET.get("service", ""))
    start = services.parse_date(request.GET.get("from"), "from") if request.GET.get("from") else services.today(now)
    try:
        days = int(request.GET.get("days", 14))
    except ValueError:
        raise ValidationError("days must be a number.", fields={"days": "Use a number."})
    return JsonResponse({"service": service.slug, "days": services.get_availability_summary(service, start, days, now)})


@api_view("POST")
def holds(request: HttpRequest) -> JsonResponse:
    now = timezone.now()
    body = parse_json(request)
    service = services.resolve_service(str(body.get("service", "")))
    day = services.parse_date(body.get("date"))
    start_min = body.get("start_min")
    if isinstance(start_min, bool) or not isinstance(start_min, int):
        raise ValidationError("Please pick a time from the timetable.", fields={"start_min": "Must be an integer."})
    hold = services.create_hold(service, day, start_min, now)
    return JsonResponse(hold_json(hold, now), status=201)


@api_view("DELETE")
def hold_detail(request: HttpRequest, token: str) -> HttpResponse:
    services.release_hold(token)
    return HttpResponse(status=204)


@api_view("POST")
def bookings(request: HttpRequest) -> JsonResponse:
    now = timezone.now()
    body = parse_json(request)
    client = body.get("client") if isinstance(body.get("client"), dict) else {}
    phone = normalise_ghana_phone(str(client.get("phone", "")))
    details = services.ClientDetails(
        name=str(client.get("name", "")).strip(),
        phone=phone or "",
        email=str(client.get("email", "")).strip(),
        notes=str(client.get("notes", "")).strip(),
    )
    booking, created = services.confirm_booking(
        str(body.get("token", "")), details, now, policy_accepted=body.get("policy_accepted") is True
    )
    return JsonResponse({"booking": booking_public(booking, now), "created": created}, status=201 if created else 200)


@api_view("GET")
def booking_detail(request: HttpRequest, reference: str) -> JsonResponse:
    now = timezone.now()
    phone = normalise_ghana_phone(request.GET.get("phone", ""))
    booking = services.lookup_booking(reference, phone=phone, key=request.GET.get("key", ""))
    return JsonResponse({"booking": booking_public(booking, now)})
