"""
Pure availability maths. No storage, no request, no clock (ARCH §4.3).
Mirrored in static/js/utils/time.js, so keep the two in step.

All times are integer minutes after midnight. Intervals are half-open
[start, end): an appointment ending at 12:00 doesn't overlap one starting at 12:00.
"""
from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import TypedDict

AVAILABLE = "available"
TAKEN = "taken"
TOO_SOON = "too_soon"

Interval = tuple[int, int]


class Slot(TypedDict):
    start_min: int
    end_min: int  # start + duration + buffer (what the booking would occupy)
    label: str
    status: str


def overlaps(a_start: int, a_end: int, b_start: int, b_end: int) -> bool:
    """[a_start, a_end) and [b_start, b_end) intersect iff a_start < b_end and b_start < a_end."""
    return a_start < b_end and b_start < a_end


def to_label(minutes: int) -> str:
    """600 -> '10:00'."""
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def blocks_for(start_min: int, end_min: int, step: int) -> list[int]:
    """
    Slot-block starts covering [start_min, end_min). The start is floored and the end
    ceiled to the step grid, so a misaligned interval still claims every block it touches.
    """
    first = (start_min // step) * step
    last = -(-end_min // step) * step
    return list(range(first, last, step))


def generate_slots(
    *,
    open_min: int,
    close_min: int,
    duration_min: int,
    buffer_min: int,
    step_min: int,
    busy: Iterable[Interval],
    earliest_start_min: int = 0,
) -> list[Slot]:
    """
    Every candidate start for one day, each with a status (IMPLEMENTATION §7.2).

    - Candidates run from open_min in step_min steps while start + duration <= close.
      The buffer may spill past closing time (the cleanup doesn't need to fit).
    - TAKEN if [start, start + duration + buffer) overlaps any busy interval.
    - TOO_SOON if start < earliest_start_min (minimum notice / past times).
    Taken slots are returned, not hidden, so the UI can show them as Booked.
    """
    busy_list: Sequence[Interval] = sorted(busy)
    need = duration_min + buffer_min
    slots: list[Slot] = []
    t = open_min
    while t + duration_min <= close_min:
        end = t + need
        if t < earliest_start_min:
            status = TOO_SOON
        elif any(overlaps(t, end, b_start, b_end) for b_start, b_end in busy_list):
            status = TAKEN
        else:
            status = AVAILABLE
        slots.append({"start_min": t, "end_min": end, "label": to_label(t), "status": status})
        t += step_min
    return slots


def nearest_alternatives(slots: Sequence[Slot], target_start: int, n: int = 3) -> list[Slot]:
    """Up to n available slots closest to target_start, returned in time order. Ties go to the later slot."""
    available = [s for s in slots if s["status"] == AVAILABLE and s["start_min"] != target_start]
    available.sort(key=lambda s: (abs(s["start_min"] - target_start), -s["start_min"]))
    return sorted(available[:n], key=lambda s: s["start_min"])


def count_available(slots: Sequence[Slot]) -> int:
    return sum(1 for s in slots if s["status"] == AVAILABLE)
