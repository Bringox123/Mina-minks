from __future__ import annotations

from datetime import date, datetime

from django.test import SimpleTestCase

from booking import aftercare
from booking.availability import (
    AVAILABLE,
    TAKEN,
    TOO_SOON,
    blocks_for,
    generate_slots,
    nearest_alternatives,
    overlaps,
    to_label,
)


def slots(**kw):
    base = dict(open_min=540, close_min=1080, duration_min=105, buffer_min=15, step_min=15, busy=[])
    base.update(kw)
    return generate_slots(**base)


class OverlapTests(SimpleTestCase):
    def test_touching_intervals_do_not_overlap(self) -> None:
        self.assertFalse(overlaps(600, 690, 690, 780))
        self.assertFalse(overlaps(690, 780, 600, 690))

    def test_containment_overlaps(self) -> None:
        self.assertTrue(overlaps(600, 780, 630, 660))
        self.assertTrue(overlaps(630, 660, 600, 780))

    def test_partial_overlap(self) -> None:
        self.assertTrue(overlaps(600, 700, 690, 780))

    def test_identical(self) -> None:
        self.assertTrue(overlaps(600, 700, 600, 700))

    def test_disjoint(self) -> None:
        self.assertFalse(overlaps(600, 650, 700, 750))


class GenerateSlotsTests(SimpleTestCase):
    def test_last_start_respects_duration_not_buffer(self) -> None:
        result = slots()
        # 18:00 close, 105 min -> last start 16:15 (buffer may spill past close).
        self.assertEqual(result[-1]["label"], "16:15")
        self.assertEqual(result[0]["label"], "09:00")
        self.assertEqual(result[0]["end_min"], 540 + 120)

    def test_busy_marks_overlapping_starts_taken(self) -> None:
        # Mega Volume 10:00 -> 12:30 + buffer = [600, 765)
        # Classic Refill (75 min + 15 buffer) against it:
        result = {s["start_min"]: s["status"] for s in slots(duration_min=75, busy=[(600, 765)])}
        self.assertEqual(result[540], TAKEN)  # 09:00 needs [540, 630): runs into 10:00
        self.assertEqual(result[660], TAKEN)  # 11:00 never shares a start, still overlaps (§7.1)
        self.assertEqual(result[750], TAKEN)
        self.assertEqual(result[765], AVAILABLE)  # 12:45 touches the end exactly: free

    def test_too_soon(self) -> None:
        result = slots(earliest_start_min=605)
        self.assertEqual(result[0]["status"], TOO_SOON)
        statuses = {s["start_min"]: s["status"] for s in result}
        self.assertEqual(statuses[600], TOO_SOON)
        self.assertEqual(statuses[615], AVAILABLE)

    def test_too_soon_wins_over_taken(self) -> None:
        result = slots(earliest_start_min=24 * 60, busy=[(600, 700)])
        self.assertTrue(all(s["status"] == TOO_SOON for s in result))

    def test_no_candidates_when_duration_exceeds_day(self) -> None:
        self.assertEqual(slots(open_min=540, close_min=600, duration_min=90), [])


class HelpersTests(SimpleTestCase):
    def test_label(self) -> None:
        self.assertEqual(to_label(0), "00:00")
        self.assertEqual(to_label(605), "10:05")

    def test_blocks_for_covers_interval(self) -> None:
        self.assertEqual(blocks_for(600, 720, 15), [600, 615, 630, 645, 660, 675, 690, 705])
        self.assertEqual(blocks_for(605, 625, 15), [600, 615])  # misaligned: floor/ceil

    def test_nearest_alternatives(self) -> None:
        s = slots(busy=[(600, 720)])
        alts = nearest_alternatives(s, 630, 3)
        self.assertEqual(len(alts), 3)
        self.assertTrue(all(a["status"] == AVAILABLE for a in alts))
        self.assertEqual([a["start_min"] for a in alts], sorted(a["start_min"] for a in alts))
        self.assertIn(720, [a["start_min"] for a in alts])


class AftercareTests(SimpleTestCase):
    def test_keep_dry_and_refill_window(self) -> None:
        # Hybrid on Wed 3 Dec 10:00-11:45 -> keep dry until Fri 5 Dec 11:45; refill 17-24 Dec.
        day = date(2026, 12, 3)
        self.assertEqual(aftercare.keep_dry_until(day, 705), datetime(2026, 12, 5, 11, 45))
        self.assertEqual(aftercare.refill_window(day), (date(2026, 12, 17), date(2026, 12, 24)))
        self.assertFalse(aftercare.is_late_for_refill(day, date(2026, 12, 24)))
        self.assertTrue(aftercare.is_late_for_refill(day, date(2026, 12, 25)))

    def test_refill_mapping(self) -> None:
        self.assertEqual(aftercare.refill_options("mm-classic"), (["mm-classic-refill"], False))
        refills, ask = aftercare.refill_options("hybrid")
        self.assertTrue(ask)
        self.assertEqual(len(refills), 2)
