import logging

from django.apps import AppConfig

logger = logging.getLogger("minaminks")


class BookingConfig(AppConfig):
    name = "booking"

    def ready(self) -> None:
        # Memory store only: pre-book a few slots so the demo grid isn't empty.
        # Firestore keeps its data; run `manage.py reset_demo` there instead.
        from django.conf import settings

        if settings.DEMO_AUTOSEED and settings.DATA_BACKEND == "memory":
            from .demo import seed_demo_bookings

            try:
                seed_demo_bookings()
            except Exception:  # noqa: BLE001 - never block startup on demo data
                logger.exception("demo seed failed")
