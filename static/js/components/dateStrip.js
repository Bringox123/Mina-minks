// Date strip (DESIGN §10.6): 14 day pills; Full / Closed states; arrows on md+.
import { t } from "../copy.js";
import { h } from "../utils/dom.js";
import { dayOfMonth, formatDay, weekdayShort } from "../utils/time.js";
import { icon } from "./icons.js";

/**
 * days: [{date, closed, open_count, beyond_horizon?}]
 * opts: {selected, onSelect(date), onShift(direction)}
 */
export function dateStrip(days, { selected, onSelect, onShift, canGoBack = true } = {}) {
  const scroller = h("div", { class: "date-strip__scroller", role: "group", "aria-label": t("timetable.dates") });
  for (const day of days) {
    const closed = day.closed || day.beyond_horizon;
    const full = !closed && day.open_count === 0;
    const note = closed ? t("day.pill.closed") : full ? t("day.pill.full") : "";
    const state = closed ? t("day.pill.closed") : full ? t("day.pill.full") : t("day.pill.open", { n: day.open_count });
    scroller.append(
      h(
        "button",
        {
          class: `day-pill${closed ? " day-pill--closed" : ""}${full ? " day-pill--full" : ""}`,
          type: "button",
          disabled: closed,
          dataset: { date: day.date },
          aria: { pressed: String(day.date === selected), label: t("day.aria", { date: formatDay(day.date), state }) },
        },
        h("span", { class: "day-pill__weekday", text: weekdayShort(day.date) }),
        h("span", { class: "day-pill__day", text: dayOfMonth(day.date) }),
        note ? h("span", { class: "day-pill__note", text: note }) : null
      )
    );
  }
  scroller.addEventListener("click", (e) => {
    const pill = e.target.closest("[data-date]");
    if (pill && !pill.disabled && onSelect) onSelect(pill.dataset.date);
  });
  // Arrow keys move between pills (DESIGN §17 bonus).
  scroller.addEventListener("keydown", (e) => {
    if (e.key !== "ArrowRight" && e.key !== "ArrowLeft") return;
    const pills = [...scroller.querySelectorAll("button:not(:disabled)")];
    const i = pills.indexOf(document.activeElement);
    if (i === -1) return;
    const next = pills[i + (e.key === "ArrowRight" ? 1 : -1)];
    if (next) {
      e.preventDefault();
      next.focus();
    }
  });

  const arrow = (dir) =>
    h(
      "button",
      {
        class: "icon-btn date-strip__arrow",
        type: "button",
        disabled: dir < 0 && !canGoBack,
        "aria-label": dir < 0 ? t("timetable.prevDays") : t("timetable.nextDays"),
        onclick: () => onShift && onShift(dir),
      },
      icon(dir < 0 ? "chevron-left" : "chevron-right", 20)
    );

  const strip = h("div", { class: "date-strip" }, arrow(-1), scroller, arrow(1));
  // Keep the selected day in view.
  requestAnimationFrame(() => {
    const sel = scroller.querySelector('[aria-pressed="true"]');
    if (sel) sel.scrollIntoView({ block: "nearest", inline: "center" });
  });
  return strip;
}

export function dateStripSkeleton(count = 7) {
  const row = h("div", { class: "date-strip__scroller", "aria-hidden": "true" });
  for (let i = 0; i < count; i++) row.append(h("div", { class: "skeleton day-pill" }));
  return h("div", { class: "date-strip" }, row);
}
