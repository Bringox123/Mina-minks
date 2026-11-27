"""
The Store contract test-suite. Any Store implementation must pass all of it.

Usage (see data/tests.py):

    class MyStoreContractTests(StoreContract, SimpleTestCase):
        def make_store(self) -> Store:
            store = MyStore(...)
            store.reset(load_seed())  # tests assume a freshly seeded, empty store
            return store

These tests protect the judged feature (no double-booking). If one fails, the
store is wrong. Don't edit the test to fit the store.
"""
from __future__ import annotations

import threading
import uuid
from datetime import date, datetime, timedelta, timezone
from decimal import Decimal

from .base import Store
from .errors import (
    BookingNotFound,
    DuplicateReference,
    HoldExpiredError,
    HoldNotFound,
    SlotConflict,
    StatusConflict,
)
from .records import BlockedTime, Booking, Hold, SeedData
from .seed import load_seed

NOW = datetime(2026, 12, 1, 8, 0, tzinfo=timezone.utc)
DAY = date(2026, 12, 2)  # a Wednesday
STEP = 15


def blocks(start: int, end: int) -> list[int]:
    return list(range(start, end, STEP))


def make_hold(start: int = 600, end: int = 720, day: date = DAY, ttl: int = 300, token: str | None = None) -> Hold:
    return Hold(
        token=token or uuid.uuid4().hex,
        service_slug="hybrid",
        date=day,
        start_min=start,
        end_min=end,
        expires_at=NOW + timedelta(seconds=ttl),
        created_at=NOW,
    )


def make_booking(hold: Hold, reference: str = "MM-TEST") -> Booking:
    return Booking(
        reference=reference,
        service_slug=hold.service_slug,
        service_name="Hybrid",
        price_ghs=Decimal("350.00"),
        duration_min=105,
        date=hold.date,
        start_min=hold.start_min,
        end_min=hold.end_min,
        client_name="Ama Test",
        client_phone="+233241234567",
        client_email="",
        notes="",
        status="confirmed",
        deposit_paid=True,
        hold_token=hold.token,
        created_at=NOW,
        updated_at=NOW,
    )


class StoreContract:
    """Mixin. Concrete classes provide make_store() and inherit from a TestCase."""

    def make_store(self) -> Store:  # pragma: no cover - overridden
        raise NotImplementedError

    def setUp(self) -> None:  # noqa: N802 (unittest API)
        super().setUp()  # type: ignore[misc]
        self.store = self.make_store()

    # helpers ----------------------------------------------------------------

    def _hold_and_confirm(self, start: int = 600, end: int = 720, ref: str = "MM-TEST", day: date = DAY) -> Booking:
        hold = self.store.insert_hold(make_hold(start, end, day=day), blocks(start, end))
        booking, created = self.store.confirm_hold(hold.token, make_booking(hold, ref), blocks(start, end), NOW)
        assert created
        return booking

    # catalog ----------------------------------------------------------------

    def test_seeded_catalog_round_trips(self) -> None:
        seed: SeedData = load_seed()
        services = self.store.list_services()
        self.assertEqual([s.slug for s in services], [s.slug for s in seed.services])
        hybrid = self.store.get_service("hybrid")
        self.assertIsNotNone(hybrid)
        self.assertEqual(hybrid.price_ghs, Decimal("350"))
        self.assertEqual(hybrid.duration_min, 105)
        self.assertEqual(hybrid.best_for, ("fuller but wearable", "everyday", "events"))
        self.assertIsNone(self.store.get_service("removal").price_ghs)
        self.assertIsNone(self.store.get_service("nope"))

    def test_looks_filter_by_style(self) -> None:
        looks = self.store.list_looks()
        self.assertEqual(len(looks), len(load_seed().looks))
        wet = self.store.list_looks("wet")
        self.assertTrue(wet)
        self.assertTrue(all(l.style == "wet" for l in wet))

    def test_opening_hours(self) -> None:
        hours = self.store.get_opening_hours()
        self.assertNotIn(0, hours)  # Monday closed
        self.assertEqual((hours[2].open_min, hours[2].close_min), (540, 1080))

    def test_blocked_times_crud_and_range(self) -> None:
        bt = BlockedTime(id="b1", date=DAY, start_min=780, end_min=840, reason="Lunch")
        self.store.create_blocked_time(bt)
        self.store.create_blocked_time(BlockedTime(id="b2", date=DAY + timedelta(days=5), start_min=600, end_min=660))
        self.assertEqual(self.store.list_blocked_times(DAY, DAY), [bt])
        self.assertEqual(len(self.store.list_blocked_times(DAY, DAY + timedelta(days=5))), 2)
        self.assertTrue(self.store.delete_blocked_time("b1"))
        self.assertFalse(self.store.delete_blocked_time("b1"))

    # holds ------------------------------------------------------------------

    def test_insert_hold_then_overlap_conflicts(self) -> None:
        self.store.insert_hold(make_hold(600, 720), blocks(600, 720))
        with self.assertRaises(SlotConflict):
            self.store.insert_hold(make_hold(630, 750), blocks(630, 750))

    def test_failed_hold_writes_nothing(self) -> None:
        self.store.insert_hold(make_hold(600, 720), blocks(600, 720))
        loser = make_hold(690, 810)
        with self.assertRaises(SlotConflict):
            self.store.insert_hold(loser, blocks(690, 810))
        self.assertIsNone(self.store.get_hold(loser.token))
        # 720..810 must still be free: if the loser leaked blocks, this would conflict.
        self.store.insert_hold(make_hold(720, 810), blocks(720, 810))

    def test_touching_intervals_do_not_conflict(self) -> None:
        self.store.insert_hold(make_hold(600, 690), blocks(600, 690))
        self.store.insert_hold(make_hold(690, 780), blocks(690, 780))

    def test_same_time_other_day_is_fine(self) -> None:
        self.store.insert_hold(make_hold(600, 720), blocks(600, 720))
        self.store.insert_hold(make_hold(600, 720, day=DAY + timedelta(days=1)), blocks(600, 720))

    def test_delete_hold_frees_blocks(self) -> None:
        hold = self.store.insert_hold(make_hold(600, 720), blocks(600, 720))
        self.assertTrue(self.store.delete_hold(hold.token))
        self.assertFalse(self.store.delete_hold(hold.token))
        self.assertIsNone(self.store.get_hold(hold.token))
        self.store.insert_hold(make_hold(600, 720), blocks(600, 720))

    def test_list_holds_includes_expired(self) -> None:
        live = self.store.insert_hold(make_hold(600, 660, ttl=300), blocks(600, 660))
        dead = self.store.insert_hold(make_hold(700, 760, ttl=-1), blocks(700, 760))
        tokens = {h.token for h in self.store.list_holds(DAY, DAY)}
        self.assertEqual(tokens, {live.token, dead.token})
        got = self.store.get_hold(live.token)
        self.assertEqual(got.expires_at, live.expires_at)
        self.assertEqual(got.date, DAY)

    def test_purge_expired_holds(self) -> None:
        live = self.store.insert_hold(make_hold(600, 660, ttl=300), blocks(600, 660))
        dead = self.store.insert_hold(make_hold(700, 760, ttl=-1), blocks(700, 760))
        self.assertEqual(self.store.purge_expired_holds(NOW), 1)
        self.assertIsNone(self.store.get_hold(dead.token))
        self.assertIsNotNone(self.store.get_hold(live.token))
        self.store.insert_hold(make_hold(700, 760), blocks(700, 760))  # freed
        self.assertEqual(self.store.purge_expired_holds(NOW), 0)

    # confirm ----------------------------------------------------------------

    def test_confirm_converts_hold_to_booking(self) -> None:
        booking = self._hold_and_confirm()
        self.assertEqual(self.store.get_booking("MM-TEST"), booking)
        self.assertIsNone(self.store.get_hold(booking.hold_token))
        self.assertEqual(self.store.find_booking_by_hold_token(booking.hold_token), booking)
        with self.assertRaises(SlotConflict):  # blocks now owned by the booking
            self.store.insert_hold(make_hold(705, 765), blocks(705, 765))

    def test_confirm_is_idempotent(self) -> None:
        first = self._hold_and_confirm()
        again, created = self.store.confirm_hold(
            first.hold_token, make_booking(make_hold(token=first.hold_token), "MM-OTHR"), blocks(600, 720), NOW
        )
        self.assertFalse(created)
        self.assertEqual(again.reference, "MM-TEST")
        self.assertIsNone(self.store.get_booking("MM-OTHR"))
        self.assertEqual(len(self.store.list_bookings(DAY, DAY)), 1)

    def test_confirm_missing_hold(self) -> None:
        with self.assertRaises(HoldNotFound):
            self.store.confirm_hold("missing", make_booking(make_hold()), blocks(600, 720), NOW)

    def test_confirm_expired_hold(self) -> None:
        hold = self.store.insert_hold(make_hold(600, 720, ttl=-1), blocks(600, 720))
        with self.assertRaises(HoldExpiredError):
            self.store.confirm_hold(hold.token, make_booking(hold), blocks(600, 720), NOW)
        self.assertIsNone(self.store.get_booking("MM-TEST"))
        self.assertIsNone(self.store.get_hold(hold.token))
        self.store.insert_hold(make_hold(600, 720), blocks(600, 720))  # blocks freed

    def test_confirm_duplicate_reference_rolls_back(self) -> None:
        self._hold_and_confirm(ref="MM-DUPE")
        hold2 = self.store.insert_hold(make_hold(780, 900), blocks(780, 900))
        with self.assertRaises(DuplicateReference):
            self.store.confirm_hold(hold2.token, make_booking(hold2, "MM-DUPE"), blocks(780, 900), NOW)
        # Rollback: the hold and its blocks are untouched, so a retry with a fresh reference works.
        self.assertIsNotNone(self.store.get_hold(hold2.token))
        with self.assertRaises(SlotConflict):
            self.store.insert_hold(make_hold(780, 840), blocks(780, 840))
        booking, created = self.store.confirm_hold(hold2.token, make_booking(hold2, "MM-NEW1"), blocks(780, 900), NOW)
        self.assertTrue(created)

    def test_confirm_conflict_rolls_back(self) -> None:
        # The booking asks for a block owned by someone else. No orphan booking may remain.
        other = self.store.insert_hold(make_hold(720, 780), blocks(720, 780))
        hold = self.store.insert_hold(make_hold(600, 720), blocks(600, 720))
        with self.assertRaises(SlotConflict):
            self.store.confirm_hold(hold.token, make_booking(hold), blocks(600, 735), NOW)
        self.assertIsNone(self.store.get_booking("MM-TEST"))
        self.assertIsNotNone(self.store.get_hold(hold.token))
        self.assertIsNotNone(self.store.get_hold(other.token))

    # status / move ----------------------------------------------------------

    def test_cancel_releases_blocks(self) -> None:
        self._hold_and_confirm()
        updated = self.store.update_booking_status(
            "MM-TEST", "cancelled", allowed_from={"confirmed"}, release_blocks=True, now=NOW + timedelta(minutes=1)
        )
        self.assertEqual(updated.status, "cancelled")
        self.assertEqual(updated.updated_at, NOW + timedelta(minutes=1))
        self.assertEqual(self.store.get_booking("MM-TEST").status, "cancelled")
        self.store.insert_hold(make_hold(600, 720), blocks(600, 720))

    def test_complete_keeps_blocks(self) -> None:
        self._hold_and_confirm()
        self.store.update_booking_status("MM-TEST", "completed", {"confirmed"}, release_blocks=False, now=NOW)
        with self.assertRaises(SlotConflict):
            self.store.insert_hold(make_hold(600, 720), blocks(600, 720))

    def test_status_conflict(self) -> None:
        self._hold_and_confirm()
        with self.assertRaises(StatusConflict) as ctx:
            self.store.update_booking_status("MM-TEST", "completed", {"pending"}, release_blocks=False, now=NOW)
        self.assertEqual(ctx.exception.current, "confirmed")
        with self.assertRaises(BookingNotFound):
            self.store.update_booking_status("MM-NONE", "cancelled", {"confirmed"}, True, NOW)

    def test_move_booking_into_free_time(self) -> None:
        self._hold_and_confirm(600, 720)
        moved = self.store.move_booking("MM-TEST", DAY, 630, 750, blocks(630, 750), NOW)  # overlaps itself: OK
        self.assertEqual((moved.start_min, moved.end_min), (630, 750))
        self.store.insert_hold(make_hold(600, 630), blocks(600, 630))  # old head freed
        with self.assertRaises(SlotConflict):
            self.store.insert_hold(make_hold(735, 765), blocks(735, 765))

    def test_move_booking_to_other_day(self) -> None:
        self._hold_and_confirm(600, 720)
        other_day = DAY + timedelta(days=1)
        moved = self.store.move_booking("MM-TEST", other_day, 600, 720, blocks(600, 720), NOW)
        self.assertEqual(moved.date, other_day)
        self.store.insert_hold(make_hold(600, 720), blocks(600, 720))  # original day freed

    def test_move_booking_conflict_is_atomic(self) -> None:
        self._hold_and_confirm(600, 720, ref="MM-AAAA")
        self._hold_and_confirm(780, 900, ref="MM-BBBB")
        with self.assertRaises(SlotConflict):
            self.store.move_booking("MM-AAAA", DAY, 750, 870, blocks(750, 870), NOW)
        unchanged = self.store.get_booking("MM-AAAA")
        self.assertEqual((unchanged.start_min, unchanged.end_min), (600, 720))
        with self.assertRaises(SlotConflict):  # still owns its original blocks
            self.store.insert_hold(make_hold(600, 615), blocks(600, 615))
        with self.assertRaises(BookingNotFound):
            self.store.move_booking("MM-NONE", DAY, 600, 720, blocks(600, 720), NOW)

    def test_list_bookings_filters(self) -> None:
        self._hold_and_confirm(600, 720, ref="MM-AAAA")
        self._hold_and_confirm(780, 900, ref="MM-BBBB")
        self._hold_and_confirm(600, 720, ref="MM-CCCC", day=DAY + timedelta(days=3))
        self.store.update_booking_status("MM-BBBB", "cancelled", {"confirmed"}, True, NOW)
        self.assertEqual([b.reference for b in self.store.list_bookings(DAY, DAY)], ["MM-AAAA", "MM-BBBB"])
        self.assertEqual(
            [b.reference for b in self.store.list_bookings(DAY, DAY + timedelta(days=3), statuses={"confirmed"})],
            ["MM-AAAA", "MM-CCCC"],
        )
        booking = self.store.get_booking("MM-AAAA")
        self.assertEqual(booking.price_ghs, Decimal("350.00"))
        self.assertEqual(booking.created_at, NOW)
        self.assertEqual(booking.client_phone, "+233241234567")

    # reset ------------------------------------------------------------------

    def test_reset_clears_everything(self) -> None:
        booking = self._hold_and_confirm()
        self.store.insert_hold(make_hold(780, 840), blocks(780, 840))
        self.store.create_blocked_time(BlockedTime(id="b1", date=DAY, start_min=900, end_min=960))
        self.store.reset(load_seed())
        self.assertEqual(self.store.list_bookings(DAY, DAY), [])
        self.assertEqual(self.store.list_holds(DAY, DAY), [])
        self.assertEqual(self.store.list_blocked_times(DAY, DAY), [])
        self.assertIsNone(self.store.find_booking_by_hold_token(booking.hold_token))
        self.store.insert_hold(make_hold(600, 840), blocks(600, 840))  # all blocks free
        self.assertEqual(self.store.health(), "ok")

    # concurrency ------------------------------------------------------------

    def test_concurrent_overlapping_holds_exactly_one_wins(self) -> None:
        """ARCHITECTURE §7.3: simultaneous requests can't both win."""
        results: list[str] = []
        lock = threading.Lock()
        barrier = threading.Barrier(8)

        def attempt(i: int) -> None:
            start = 600 + (i % 4) * 15  # all overlap [600, 765)
            hold = make_hold(start, start + 120)
            barrier.wait()
            try:
                self.store.insert_hold(hold, blocks(start, start + 120))
                outcome = "won"
            except SlotConflict:
                outcome = "lost"
            with lock:
                results.append(outcome)

        threads = [threading.Thread(target=attempt, args=(i,)) for i in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=60)
        self.assertEqual(len(results), 8)
        self.assertEqual(results.count("won"), 1, results)

    def test_concurrent_double_confirm_creates_one_booking(self) -> None:
        hold = self.store.insert_hold(make_hold(600, 720), blocks(600, 720))
        created_flags: list[bool] = []
        errors: list[Exception] = []
        lock = threading.Lock()
        barrier = threading.Barrier(4)

        def attempt(i: int) -> None:
            barrier.wait()
            try:
                _, created = self.store.confirm_hold(
                    hold.token, make_booking(hold, f"MM-CON{i}"), blocks(600, 720), NOW
                )
                with lock:
                    created_flags.append(created)
            except Exception as exc:  # noqa: BLE001
                with lock:
                    errors.append(exc)

        threads = [threading.Thread(target=attempt, args=(i,)) for i in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join(timeout=60)
        self.assertEqual(errors, [])
        self.assertEqual(created_flags.count(True), 1)
        self.assertEqual(len(self.store.list_bookings(DAY, DAY)), 1)
