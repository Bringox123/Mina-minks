"""
`python manage.py reset_demo`. Wipe bookings/holds/blocked times, reload the
sample catalog and hours, and pre-book a few demo slots (ARCH §16.3).

With DATA_BACKEND=memory this only affects the process running the command,
so the running server re-seeds itself on start. It's mainly useful for
Firestore, where data persists between runs.
"""
from __future__ import annotations

from django.conf import settings
from django.core.management.base import BaseCommand

from booking.demo import seed_demo_bookings
from data import get_store
from data.seed import load_seed


class Command(BaseCommand):
    help = "Reset the demo data: sample menu, hours and a few pre-booked slots."

    def add_arguments(self, parser) -> None:  # type: ignore[no-untyped-def]
        parser.add_argument("--empty", action="store_true", help="Don't create sample bookings.")
        parser.add_argument("--yes", action="store_true", help="Don't ask for confirmation (Firestore).")

    def handle(self, *args, **options) -> None:  # type: ignore[no-untyped-def]
        backend = settings.DATA_BACKEND
        if backend != "memory" and not options["yes"]:
            answer = input(f"This deletes ALL bookings in the {backend} store. Type 'reset' to continue: ")
            if answer.strip() != "reset":
                self.stdout.write("Cancelled.")
                return
        store = get_store()
        store.reset(load_seed())
        created = [] if options["empty"] else seed_demo_bookings()
        self.stdout.write(self.style.SUCCESS(f"Reset {backend} store: {len(created)} sample bookings created."))
        for b in created:
            self.stdout.write(f"  {b.reference}  {b.date}  {b.start_min // 60:02d}:{b.start_min % 60:02d}  {b.service_name}  [{b.status}]")
        if backend == "memory":
            self.stdout.write(
                "Note: the memory store lives inside each process. Restart `runserver` to reset the server's data."
            )
