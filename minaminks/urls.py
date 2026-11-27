from django.urls import include, path

from core import views as core_views

urlpatterns = [
    path("", core_views.index, name="index"),
    path("api/health", core_views.health, name="health"),
    path("api/", include("catalog.urls")),
    path("api/", include("booking.urls")),
    path("api/", include("assistant.urls")),
    path("studio/", include("studio.urls")),
]

handler404 = "core.views.not_found"
handler500 = "core.views.server_error"
