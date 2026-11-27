from django.urls import path

from . import views

urlpatterns = [
    path("services", views.services, name="services"),
    path("services/<slug:slug>", views.service_detail, name="service-detail"),
    path("looks", views.looks, name="looks"),
]
