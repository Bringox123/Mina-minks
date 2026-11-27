// Slot grid (DESIGN §10.7, §13). Layer L1 of double-booking prevention:
// anything not available renders as a DISABLED button, struck through and labelled.
// Booked slots stay visible on purpose: hiding them would hide the proof.
//
// Pure component: slots + callbacks in, element out. One delegated listener.
import { t } from "../copy.js";
import { h } from "../utils/dom.js";
import { partOfDay } from "../utils/time.js";

const GROUPS = ["morning", "afternoon", "evening"];

/**
 * slots: [{start_min, end_min, label, status, client_name?}]
 * opts: {selectedStart, justTaken: Set<number>, onPick(slot), provider: bool, ariaLabel}
 * Returns an element with .setGhost(startMin|null) for the duration "ghost band".
 */
export function slotGrid(slots, opts = {}) {
  const { selectedStart = null, justTaken = new Set(), onPick, provider = false } = opts;
  const root = h("div", { class: "stack", dataset: { slotGrid: "" } });
  const byStart = new Map(slots.map((s) => [s.start_min, s]));

  for (const group of GROUPS) {
    const groupSlots = slots.filter((s) => partOfDay(s.start_min) === group);
    if (!groupSlots.length) continue;
    const titleId = `slots-${group}-${Math.random().toString(36).slice(2, 6)}`;
    const grid = h("div", { class: "slot-grid", role: "group", "aria-labelledby": titleId });
    for (const slot of groupSlots) grid.append(slotButton(slot, slot.start_min === selectedStart, justTaken.has(slot.start_min), provider));
    root.append(
      h("section", { class: "slot-group" }, h("h3", { class: "slot-group__title", id: titleId, text: t(`timetable.${group}`) }), grid)
    );
  }

  root.addEventListener("click", (e) => {
    const btn = e.target.closest("button[data-start]");
    if (!btn || btn.disabled) return;
    const slot = byStart.get(Number(btn.dataset.start));
    if (slot && onPick) onPick(slot, btn);
  });

  // Ghost band: light gold across every 15-min slot the appointment would occupy.
  let pinned = selectedStart;
  const paint = (start) => {
    const slot = start === null ? null : byStart.get(start);
    for (const btn of root.querySelectorAll("button[data-start]")) {
      const s = Number(btn.dataset.start);
      btn.classList.toggle("slot--ghost", Boolean(slot) && s >= slot.start_min && s < slot.end_min);
    }
  };
  const hoverable = window.matchMedia("(hover: hover)").matches;
  if (hoverable) {
    root.addEventListener("mouseover", (e) => {
      const btn = e.target.closest("button[data-start]");
      if (btn && !btn.disabled) paint(Number(btn.dataset.start));
    });
    root.addEventListener("mouseleave", () => paint(pinned));
  }
  root.addEventListener("focusin", (e) => {
    const btn = e.target.closest("button[data-start]");
    if (btn && !btn.disabled) paint(Number(btn.dataset.start));
  });
  root.addEventListener("focusout", () => paint(pinned));
  root.setGhost = (start) => {
    pinned = start;
    paint(start);
  };
  paint(pinned);
  return root;
}

function slotButton(slot, mine, justTaken, provider) {
  const status = mine ? "mine" : slot.status;
  const disabled = !mine && slot.status !== "available";
  const classes = ["slot", `slot--${slot.status}`];
  if (justTaken) classes.push("slot--just-taken");
  const label =
    slot.status === "taken" && !mine
      ? h("span", { class: "slot__label", text: t("slot.booked") })
      : slot.status === "too_soon" && !mine
        ? h("span", { class: "slot__label", text: t("slot.tooSoon") })
        : null;
  return h(
    "button",
    {
      class: classes.join(" "),
      type: "button",
      disabled,
      dataset: { start: slot.start_min },
      aria: { pressed: mine ? "true" : "false", label: t(`slot.aria.${status}`, { time: slot.label }) },
    },
    h("span", { class: "slot__time", text: slot.label }),
    label,
    provider && slot.client_name ? h("span", { class: "slot__who", text: slot.client_name }) : null
  );
}

export function slotGridSkeleton(count = 16) {
  const grid = h("div", { class: "slot-grid", "aria-hidden": "true" });
  for (let i = 0; i < count; i++) grid.append(h("div", { class: "skeleton skeleton--slot" }));
  return h("div", { class: "stack" }, h("div", { class: "skeleton skeleton--line", style: { width: "90px" } }), grid);
}
