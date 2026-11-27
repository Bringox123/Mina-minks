// Filter chips (DESIGN §10.4). One delegated listener; state via aria-pressed.
import { h } from "../utils/dom.js";
import { icon } from "./icons.js";

/** options: [{value, label}], selected: value, onSelect(value) */
export function chipRow(options, selected, onSelect, { label = "" } = {}) {
  const row = h("div", { class: "chip-row", role: "group", "aria-label": label || null });
  for (const opt of options) {
    row.append(
      h(
        "button",
        { class: "chip", type: "button", dataset: { value: opt.value }, aria: { pressed: String(opt.value === selected) } },
        h("span", { class: "chip__check" }, icon("check", 16)),
        opt.label
      )
    );
  }
  row.addEventListener("click", (e) => {
    const chip = e.target.closest("[data-value]");
    if (!chip) return;
    for (const c of row.querySelectorAll(".chip")) c.setAttribute("aria-pressed", String(c === chip));
    onSelect(chip.dataset.value);
  });
  return row;
}

/** Plain action chips (quick replies, alternatives). */
export function actionChips(items, onPick, { className = "chat__quick", label = "" } = {}) {
  const wrap = h("div", { class: className, role: "group", "aria-label": label || null });
  items.forEach((item, i) => {
    const text = typeof item === "string" ? item : item.label;
    wrap.append(h("button", { class: "chip chip--outline", type: "button", dataset: { index: i }, text }));
  });
  wrap.addEventListener("click", (e) => {
    const chip = e.target.closest("[data-index]");
    if (chip) onPick(items[Number(chip.dataset.index)], chip);
  });
  return wrap;
}
