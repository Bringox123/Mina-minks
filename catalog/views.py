from __future__ import annotations

from django.http import HttpRequest, JsonResponse

from core.errors import NotFoundError
from core.http import api_view

from . import selectors
from .content import AFTERCARE, AFTERCARE_KIT, DEPOSIT_RATE, POLICIES
from .serializers import hours_json, look_json, service_json


@api_view("GET")
def services(request: HttpRequest) -> JsonResponse:
    """
    The active menu. Policies, aftercare and hours ride along under their own keys
    (lists are wrapped in objects so fields can be added. ARCH §10.1).
    """
    return JsonResponse(
        {
            "services": [service_json(s) for s in selectors.get_active_menu()],
            "policies": POLICIES,
            "aftercare": AFTERCARE,
            "aftercare_kit": AFTERCARE_KIT,
            "deposit_rate": str(DEPOSIT_RATE),
            "hours": hours_json(selectors.get_opening_hours()),
        }
    )


@api_view("GET")
def service_detail(request: HttpRequest, slug: str) -> JsonResponse:
    service = selectors.get_active_service(slug)
    if service is None:
        raise NotFoundError("We couldn't find that service.")
    return JsonResponse({"service": service_json(service)})


@api_view("GET")
def looks(request: HttpRequest) -> JsonResponse:
    style = (request.GET.get("category") or request.GET.get("style") or "").strip().lower() or None
    return JsonResponse({"looks": [look_json(l) for l in selectors.get_looks(style)]})
