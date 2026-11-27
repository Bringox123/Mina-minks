// Pure time helpers. Mirrors booking/availability.py, so keep the two in step.
// Times are integer minutes after midnight; intervals are half-open [start, end).
// Dates are "YYYY-MM-DD" strings in studio time (Accra = UTC+0, no DST), so UTC
// methods are used throughout to avoid the visitor's own timezone shifting days.

const WEEKDAYS_SHORT = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"];
const WEEKDAYS_LONG = ["Sunday", "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday"];
const MONTHS_SHORT = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"];
const MONTHS_LONG = [
  "January", "February", "March", "April", "May", "June",
  "July", "August", "September", "October", "November", "December",
];

/** [aStart, aEnd) and [bStart, bEnd) intersect iff aStart < bEnd && bStart < aEnd. */
export function overlaps(aStart, aEnd, bStart, bEnd) {
  return aStart < bEnd && bStart < aEnd;
}

/** 600 -> "10:00" */
export function toLabel(minutes) {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  return `${String(h).padStart(2, "0")}:${String(m).padStart(2, "0")}`;
}

/** "10:30" -> 630 */
export function fromLabel(label) {
  const [h, m] = String(label).split(":").map(Number);
  return h * 60 + m;
}

/** 292 seconds -> "4:52" */
export function mmss(totalSeconds) {
  const s = Math.max(0, Math.ceil(totalSeconds));
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export function parseISODate(iso) {
  const [y, m, d] = String(iso).split("-").map(Number);
  return new Date(Date.UTC(y, m - 1, d));
}

export function toISODate(date) {
  return date.toISOString().slice(0, 10);
}

/** Studio "today" (UTC+0). */
export function todayISO(now = new Date()) {
  return toISODate(now);
}

/** Minutes after midnight, studio time. */
export function nowMinutes(now = new Date()) {
  return now.getUTCHours() * 60 + now.getUTCMinutes();
}

export function addDays(iso, n) {
  const d = parseISODate(iso);
  d.setUTCDate(d.getUTCDate() + n);
  return toISODate(d);
}

export function daysBetween(fromIso, toIso) {
  return Math.round((parseISODate(toIso) - parseISODate(fromIso)) / 86400000);
}

export function weekdayShort(iso) {
  return WEEKDAYS_SHORT[parseISODate(iso).getUTCDay()];
}

export function weekdayLong(iso) {
  return WEEKDAYS_LONG[parseISODate(iso).getUTCDay()];
}

export function dayOfMonth(iso) {
  return parseISODate(iso).getUTCDate();
}

/** "2026-12-03" -> "Wed 3 Dec" */
export function formatDay(iso) {
  const d = parseISODate(iso);
  return `${WEEKDAYS_SHORT[d.getUTCDay()]} ${d.getUTCDate()} ${MONTHS_SHORT[d.getUTCMonth()]}`;
}

/** "2026-12-03" -> "3 Dec" */
export function formatDayMonth(iso) {
  const d = parseISODate(iso);
  return `${d.getUTCDate()} ${MONTHS_SHORT[d.getUTCMonth()]}`;
}

/** "2026-12-03" -> "Wednesday, 3 December 2026" */
export function formatLong(iso) {
  const d = parseISODate(iso);
  return `${WEEKDAYS_LONG[d.getUTCDay()]}, ${d.getUTCDate()} ${MONTHS_LONG[d.getUTCMonth()]} ${d.getUTCFullYear()}`;
}

/** "2026-12-05T11:45" -> {date: "2026-12-05", minutes: 705} */
export function splitLocalDateTime(value) {
  const [date, time = "00:00"] = String(value).split("T");
  return { date, minutes: fromLabel(time.slice(0, 5)) };
}

/** Slots whose own interval [start, start+need) overlaps [start, end). Used for the ghost band and remote updates. */
export function slotsOverlapping(slots, start, end) {
  return slots.filter((s) => overlaps(s.start_min, s.end_min, start, end));
}

/** Morning < 12:00 <= Afternoon < 16:00 <= Evening */
export function partOfDay(minutes) {
  if (minutes < 12 * 60) return "morning";
  if (minutes < 16 * 60) return "afternoon";
  return "evening";
}

/** Nearest n available slots to target, returned in time order (mirrors nearest_alternatives). */
export function nearestAvailable(slots, target, n = 3) {
  return slots
    .filter((s) => s.status === "available" && s.start_min !== target)
    .sort((a, b) => Math.abs(a.start_min - target) - Math.abs(b.start_min - target) || b.start_min - a.start_min)
    .slice(0, n)
    .sort((a, b) => a.start_min - b.start_min);
}
