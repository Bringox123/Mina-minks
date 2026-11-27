"""Service-level tests: transactions, constraints, idempotency, expiry (ARCH §15 must-haves)."""
from __future__ import annotations

from datetime import timedelta
from unittest import mock

from booking import services
from booking.exceptions import HoldExpired, InvalidTransition, SlotTaken, ValidationError
from catalog.selectors import get_active_service
from data.errors import SlotConflict

from .helpers import DAY, MONDAY, NOW, StoreTestCase

CLIENT = services.ClientDetails(name="Ama Kufuor", phone="+233241234567")


class HoldTests(StoreTestCase):
    def svc(self, slug: str):
        return get_active_service(slug)

    def test_hold_occupies_duration_plus_buffer(self) -> None:
        hold = services.create_hold(self.svc("hybrid"), DAY, 600, NOW)
        self.assertEqual((hold.start_min, hold.end_min), (600, 720))
        self.assertEqual(hold.expires_at, NOW + timedelta(seconds=300))
        blocks = sorted(b for (d, b) in self.store.blocks_snapshot())
        self.assertEqual(blocks, list(range(600, 720, 15)))

    def test_overlapping_hold_conflicts_with_alternatives(self) -> None:
        services.create_hold(self.svc("mega-volume"), DAY, 600, NOW)  # [600, 765)
        with self.assertRaises(SlotTaken) as ctx:
            services.create_hold(self.svc("classic-refill"), DAY, 660, NOW)  # §7.1 example
        alts = ctx.exception.alternatives
        self.assertEqual(len(alts), 3)
        self.assertTrue(all(a["date"] == DAY.isoformat() for a in alts))

    def test_store_is_the_referee_even_if_precheck_is_bypassed(self) -> None:
        """Simulates the race in ARCH §7.3: both requests pass the precheck, only one claim wins."""
        services.create_hold(self.svc("hybrid"), DAY, 600, NOW)
        with mock.patch("booking.services._busy_by_date", return_value={}):
            with self.assertRaises(SlotTaken):
                services.create_hold(self.svc("hybrid"), DAY, 630, NOW)

    def test_touching_bookings_allowed(self) -> None:
        services.create_hold(self.svc("hybrid"), DAY, 600, NOW)  # ends 720 incl. buffer
        services.create_hold(self.svc("hybrid"), DAY, 720, NOW)

    def test_validation(self) -> None:
        hybrid = self.svc("hybrid")
        with self.assertRaises(ValidationError):
            services.create_hold(hybrid, DAY, 605, NOW)  # not aligned (I7)
        with self.assertRaises(ValidationError):
            services.create_hold(hybrid, DAY, 990, NOW)  # 16:30 + 105 > 18:00
        with self.assertRaises(ValidationError):
            services.create_hold(hybrid, MONDAY, 600, NOW)  # closed
        at_0820 = NOW + timedelta(minutes=20)  # earliest bookable today = 09:20
        with self.assertRaises(ValidationError):
            services.create_hold(hybrid, NOW.date(), 555, at_0820)  # 09:15 is inside the 60-min notice
        services.create_hold(hybrid, NOW.date(), 570, at_0820)  # 09:30 is fine
        with self.assertRaises(ValidationError):
            services.create_hold(hybrid, DAY + timedelta(days=90), 600, NOW)  # beyond horizon

    def test_blocked_time_blocks_holds(self) -> None:
        services.add_blocked_time(DAY, 780, 840, "Lunch", NOW)
        with self.assertRaises(SlotTaken):
            services.create_hold(self.svc("mm-classic"), DAY, 720, NOW)  # [720, 825) hits lunch

    def test_expired_hold_frees_slot_lazily(self) -> None:
        hybrid = self.svc("hybrid")
        services.create_hold(hybrid, DAY, 600, NOW)
        later = NOW + timedelta(seconds=301)
        slot = next(s for s in services.get_availability(hybrid, DAY, later)["slots"] if s["start_min"] == 600)
        self.assertEqual(slot["status"], "available")
        services.create_hold(hybrid, DAY, 600, later)  # purge ran first, so this succeeds

    def test_availability_excludes_own_hold(self) -> None:
        hybrid = self.svc("hybrid")
        hold = services.create_hold(hybrid, DAY, 600, NOW)
        mine = services.get_availability(hybrid, DAY, NOW, exclude_hold=hold.token)
        theirs = services.get_availability(hybrid, DAY, NOW)
        status = lambda data: {s["start_min"]: s["status"] for s in data["slots"]}[630]  # noqa: E731
        self.assertEqual(status(mine), "available")
        self.assertEqual(status(theirs), "taken")

    def test_summary(self) -> None:
        summary = services.get_availability_summary(self.svc("hybrid"), DAY, 7, NOW)
        by_date = {d["date"]: d for d in summary}
        self.assertTrue(by_date[MONDAY.isoformat()]["closed"])
        self.assertGreater(by_date[DAY.isoformat()]["open_count"], 20)


class ConfirmTests(StoreTestCase):
    def hold(self, slug: str = "hybrid", start: int = 600):
        return services.create_hold(get_active_service(slug), DAY, start, NOW)

    def test_confirm_creates_booking(self) -> None:
        hold = self.hold()
        booking, created = services.confirm_booking(hold.token, CLIENT, NOW, policy_accepted=True)
        self.assertTrue(created)
        self.assertRegex(booking.reference, r"^MM-[A-HJ-NP-Z2-9]{4}$")
        self.assertEqual((booking.start_min, booking.end_min, booking.status), (600, 720, "confirmed"))
        self.assertIsNone(self.store.get_hold(hold.token))

    def test_double_confirm_is_idempotent(self) -> None:
        hold = self.hold()
        first, _ = services.confirm_booking(hold.token, CLIENT, NOW, policy_accepted=True)
        second, created = services.confirm_booking(hold.token, CLIENT, NOW, policy_accepted=True)
        self.assertFalse(created)
        self.assertEqual(first.reference, second.reference)
        self.assertEqual(len(self.store.list_bookings(DAY, DAY)), 1)

    def test_confirm_expired_hold(self) -> None:
        hold = self.hold()
        with self.assertRaises(HoldExpired):
            services.confirm_booking(hold.token, CLIENT, NOW + timedelta(seconds=301), policy_accepted=True)
        self.assertEqual(self.store.list_bookings(DAY, DAY), [])

    def test_confirm_requires_policy_and_valid_details(self) -> None:
        hold = self.hold()
        with self.assertRaises(ValidationError) as ctx:
            services.confirm_booking(
                hold.token, services.ClientDetails(name="A", phone=""), NOW, policy_accepted=False
            )
        self.assertEqual(set(ctx.exception.fields), {"name", "phone", "policy_accepted"})
        self.assertIsNotNone(self.store.get_hold(hold.token))  # hold survives a validation error

    def test_rollback_leaves_no_orphan_booking(self) -> None:
        """A conflict inside the store's confirm maps to 409 and leaves no booking behind.
        (Store-level rollback itself is covered by data.contract.test_confirm_conflict_rolls_back.)"""
        hold = self.hold()
        with mock.patch.object(self.store, "confirm_hold", side_effect=SlotConflict([600])):
            with self.assertRaises(SlotTaken):
                services.confirm_booking(hold.token, CLIENT, NOW, policy_accepted=True)
        self.assertEqual(self.store.list_bookings(DAY, DAY), [])
        self.assertIsNotNone(self.store.get_hold(hold.token))

    def test_duplicate_reference_retries(self) -> None:
        first, _ = services.confirm_booking(self.hold(start=600).token, CLIENT, NOW, policy_accepted=True)
        refs = iter([first.reference, first.reference, "MM-FRSH"])
        with mock.patch("booking.services.new_reference", side_effect=lambda: next(refs)):
            booking, created = services.confirm_booking(self.hold(start=780).token, CLIENT, NOW, policy_accepted=True)
        self.assertTrue(created)
        self.assertEqual(booking.reference, "MM-FRSH")


class ManageTests(StoreTestCase):
    def book(self, slug: str = "hybrid", start: int = 600):
        hold = services.create_hold(get_active_service(slug), DAY, start, NOW)
        booking, _ = services.confirm_booking(hold.token, CLIENT, NOW, policy_accepted=True)
        return booking

    def test_cancel_frees_blocks(self) -> None:
        booking = self.book()
        services.cancel_booking(booking.reference, "studio", NOW)
        self.assertEqual(self.store.get_booking(booking.reference).status, "cancelled")
        self.assertEqual(self.store.blocks_snapshot(), {})
        services.create_hold(get_active_service("hybrid"), DAY, 600, NOW)
        services.cancel_booking(booking.reference, "studio", NOW)  # idempotent

    def test_reschedule_into_free_time(self) -> None:
        booking = self.book()
        moved = services.reschedule_booking(booking.reference, DAY, 630, NOW)
        self.assertEqual((moved.start_min, moved.end_min), (630, 750))

    def test_reschedule_into_conflict_fails_atomically(self) -> None:
        a = self.book(start=600)
        self.book(start=780)
        with self.assertRaises(SlotTaken) as ctx:
            services.reschedule_booking(a.reference, DAY, 720, NOW)  # [720, 840) hits 780
        self.assertTrue(ctx.exception.alternatives)
        unchanged = self.store.get_booking(a.reference)
        self.assertEqual((unchanged.start_min, unchanged.end_min), (600, 720))
        owners = {b: o for (d, b), o in self.store.blocks_snapshot().items()}
        self.assertEqual(owners[600], ("booking", a.reference))

    def test_reschedule_conflict_detected_by_store_alone(self) -> None:
        a = self.book(start=600)
        self.book(start=780)
        with mock.patch("booking.services._busy_by_date", return_value={}):
            with self.assertRaises(SlotTaken):
                services.reschedule_booking(a.reference, DAY, 720, NOW)
        self.assertEqual(self.store.get_booking(a.reference).start_min, 600)

    def test_status_transitions(self) -> None:
        booking = self.book()
        done = services.set_status(booking.reference, "completed", NOW)
        self.assertEqual(done.status, "completed")
        self.assertTrue(self.store.blocks_snapshot())  # completed keeps its time
        with self.assertRaises(InvalidTransition):
            services.set_status(booking.reference, "no_show", NOW)
        services.set_status(booking.reference, "confirmed", NOW)  # undo
        services.set_status(booking.reference, "no_show", NOW)
        self.assertEqual(self.store.blocks_snapshot(), {})  # I4
        with self.assertRaises(InvalidTransition):
            services.reschedule_booking(booking.reference, DAY, 900, NOW)

    def test_lookup_needs_phone_or_key(self) -> None:
        from booking.exceptions import NotFound
        from booking.refs import access_key

        booking = self.book()
        self.assertEqual(services.lookup_booking(booking.reference, phone="+233241234567"), booking)
        self.assertEqual(services.lookup_booking(booking.reference.lower(), key=access_key(booking.reference)), booking)
        with self.assertRaises(NotFound):
            services.lookup_booking(booking.reference, phone="+233200000000")
        with self.assertRaises(NotFound):
            services.lookup_booking(booking.reference, key="forged")
