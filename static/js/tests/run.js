// Tiny in-browser test runner for pure helpers (ARCH §15). Open /static/tests.html.
// The overlap cases mirror booking/tests/test_availability.py, so both sides agree.
import { t } from "../copy.js";
import { duration, looksLikeGhanaPhone, money, whatsappLink } from "../utils/format.js";
import { h } from "../utils/dom.js";
import {
  addDays,
  daysBetween,
  formatDay,
  formatLong,
  fromLabel,
  mmss,
  nearestAvailable,
  overlaps,
  partOfDay,
  slotsOverlapping,
  splitLocalDateTime,
  toLabel,
  weekdayLong,
} from "../utils/time.js";

const results = [];
function test(name, fn) {
  try {
    fn();
    results.push({ name, ok: true });
  } catch (err) {
    results.push({ name, ok: false, err });
  }
}
function eq(actual, expected) {
  const a = JSON.stringify(actual);
  const e = JSON.stringify(expected);
  if (a !== e) throw new Error(`expected ${e}, got ${a}`);
}

// overlaps: half-open intervals
test("touching intervals do not overlap", () => {
  eq(overlaps(600, 690, 690, 780), false);
  eq(overlaps(690, 780, 600, 690), false);
});
test("containment overlaps", () => eq(overlaps(600, 780, 630, 660), true));
test("partial overlap", () => eq(overlaps(600, 700, 690, 780), true));
test("identical intervals overlap", () => eq(overlaps(600, 700, 600, 700), true));
test("disjoint", () => eq(overlaps(600, 650, 700, 750), false));
test("§7.1 Mega Volume 10:00 vs Classic Refill 11:00", () => eq(overlaps(600, 765, 660, 750), true));

// labels
test("toLabel", () => {
  eq(toLabel(0), "00:00");
  eq(toLabel(605), "10:05");
  eq(toLabel(1080), "18:00");
});
test("fromLabel round-trips", () => eq(fromLabel(toLabel(645)), 645));
test("mmss", () => {
  eq(mmss(292), "4:52");
  eq(mmss(59.2), "1:00");
  eq(mmss(-3), "0:00");
});

// dates (UTC-based, Accra = UTC+0)
test("addDays across month end", () => eq(addDays("2026-12-31", 1), "2027-01-01"));
test("daysBetween", () => eq(daysBetween("2026-12-03", "2026-12-24"), 21));
test("formatDay", () => eq(formatDay("2026-12-03"), "Thu 3 Dec"));
test("formatLong", () => eq(formatLong("2026-12-02"), "Wednesday, 2 December 2026"));
test("weekdayLong", () => eq(weekdayLong("2026-12-07"), "Monday"));
test("splitLocalDateTime", () => eq(splitLocalDateTime("2026-12-05T11:45"), { date: "2026-12-05", minutes: 705 }));
test("partOfDay", () => {
  eq(partOfDay(540), "morning");
  eq(partOfDay(720), "afternoon");
  eq(partOfDay(960), "evening");
});

// slot helpers
const slots = [540, 555, 570, 585, 600, 615].map((s, i) => ({
  start_min: s,
  end_min: s + 120,
  label: toLabel(s),
  status: i === 2 ? "taken" : "available",
}));
test("slotsOverlapping finds ghost band members", () =>
  eq(slotsOverlapping(slots, 600, 720).map((s) => s.start_min), [540, 555, 570, 585, 600, 615]));
test("nearestAvailable skips taken and the target", () =>
  eq(nearestAvailable(slots, 570, 3).map((s) => s.start_min), [555, 585, 600]));

// format
test("money", () => {
  eq(money("280.00"), "GH₵ 280");
  eq(money(null), t("services.askMina"));
  eq(money("0.00"), t("services.free"));
});
test("duration", () => {
  eq(duration(90), "1 h 30 min");
  eq(duration(120), "2 h");
  eq(duration(15), "15 min");
});
test("Ghana phone shapes", () => {
  for (const ok of ["024 123 4567", "0241234567", "+233 24 123 4567", "233241234567", "241234567", "00233241234567"]) eq([ok, looksLikeGhanaPhone(ok)], [ok, true]);
  for (const bad of ["", "123", "0141234567", "+44 7700 900123"]) eq([bad, looksLikeGhanaPhone(bad)], [bad, false]);
});
test("whatsappLink encodes text", () => eq(whatsappLink("+233 00", "Hi & bye"), "https://wa.me/23300?text=Hi%20%26%20bye"));

// copy
test("copy interpolation", () => eq(t("hold.active", { "mm:ss": "4:52" }), "Held for you · 4:52"));
test("missing copy key returns the key", () => eq(t("nope.missing"), "nope.missing"));

// dom: text is never parsed as HTML
test("h() sets text safely", () => {
  const el = h("p", {}, "<img src=x onerror=alert(1)>");
  eq(el.children.length, 0);
  eq(el.textContent, "<img src=x onerror=alert(1)>");
});

// report
const list = document.getElementById("results");
for (const r of results) {
  list.append(h("li", { class: r.ok ? "pass" : "fail" }, `${r.ok ? "✓" : "✗"} ${r.name}${r.ok ? "" : ` (${r.err.message})`}`));
}
const failed = results.filter((r) => !r.ok).length;
const summary = document.getElementById("summary");
summary.textContent = failed ? `${failed} of ${results.length} FAILED` : `All ${results.length} passed`;
summary.className = failed ? "fail" : "pass";
document.title = `${failed ? "✗" : "✓"} JS helper tests`;
window.__TEST_RESULTS__ = { total: results.length, failed };
