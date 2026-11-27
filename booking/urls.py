from django.urls import path

from . import views

urlpatterns = [
    path("availability", views.availability, name="availability"),
    path("availability/summary", views.availability_summary, name="availability-summary"),
    path("holds", views.holds, name="holds"),
    path("holds/<str:token>", views.hold_detail, name="hold-detail"),
    path("bookings", views.bookings, name="bookings"),
    path("bookings/<str:reference>", views.booking_detail, name="booking-detail"),
]
