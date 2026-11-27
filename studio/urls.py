from django.urls import path

from . import views

urlpatterns = [
    path("", views.day_view, name="studio-day"),
    path("login/", views.login, name="studio-login"),
    path("logout/", views.logout, name="studio-logout"),
    path("session", views.session, name="studio-session"),
    path("api/bookings/<str:reference>/status", views.booking_status, name="studio-status"),
    path("api/bookings/<str:reference>/reschedule", views.booking_reschedule, name="studio-reschedule"),
    path("api/bookings/<str:reference>/availability", views.booking_availability, name="studio-availability"),
    path("api/blocks", views.blocks, name="studio-blocks"),
    path("api/blocks/<str:blocked_id>", views.block_detail, name="studio-block-detail"),
]
