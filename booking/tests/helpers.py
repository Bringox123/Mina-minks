from __future__ import annotations

from datetime import date, datetime, timezone
from unittest import mock

from django.test import SimpleTestCase, override_settings

from data import use_store
from data.memory import MemoryStore
from data.seed import load_seed

# Tuesday 1 Dec 2026, 08:00 in Accra (UTC+0). DAY is the Wednesday after.
NOW = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
DAY = date(2026, 12, 2)
MONDAY = date(2026, 12, 7)


@override_settings(
    SLOT_STEP_MIN=15,
    BUFFER_MIN=15,
    HOLD_TTL_SECONDS=300,
    BOOKING_MIN_NOTICE_MIN=60,
    BOOKING_HORIZON_DAYS=60,
    ASSISTANT_RATE_LIMIT_PER_MIN=1000,
)
class StoreTestCase(SimpleTestCase):
    """Fresh seeded MemoryStore per test, with the clock frozen at NOW for views."""

    def setUp(self) -> None:
        super().setUp()
        self.store = MemoryStore(load_seed())
        use_store(self.store)
        self.now = NOW
        patcher = mock.patch("django.utils.timezone.now", side_effect=lambda: self.now)
        patcher.start()
        self.addCleanup(patcher.stop)

    def tearDown(self) -> None:
        use_store(None)
        super().tearDown()
