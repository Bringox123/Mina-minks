// Compare drawer (DESIGN §10.5): bar "Compare (2)" -> sheet with side-by-side columns.
import { t } from "../copy.js";
import { h } from "../utils/dom.js";
import { duration, money, upkeep } from "../utils/format.js";
import { intensityDots } from "./serviceCard.js";
import { media } from "./media.js";

const ROWS = [
  ["services.price", (s) => money(s.price_ghs), (s) => s.price_ghs ?? ""],
  ["services.duration", (s) => duration(s.duration_min), (s) => s.duration_min],
  ["services.intensity", (s) => intensityDots(s.intensity || 1), (s) => s.intensity],
  ["services.bestFor", (s) => (s.best_for || []).join(", ") || t("services.none"), (s) => (s.best_for || []).join()],
  ["services.upkeep", (s) => upkeep(s.maintenance), (s) => s.maintenance],
  ["services.refillEvery", (s) => s.refill_every || t("services.none"), (s) => s.refill_every],
];

export function compareBar(count, onOpen) {
  return h(
    "div",
    { class: "compare-bar" },
    h("button", { class: "btn btn--accent", type: "button", text: `${t("services.compareCount", { n: count })} ↑`, onclick: onOpen })
  );
}

/** Columns for the compare sheet. Values that differ across services get highlighted. */
export function compareTable(services, { onBook } = {}) {
  const wrap = h("div", { class: "compare", style: { "--compare-cols": services.length } });
  const differs = ROWS.map(([, , key]) => new Set(services.map((s) => String(key(s)))).size > 1);
  for (const s of services) {
    const col = h(
      "div",
      { class: "compare__col" },
      media({ src: s.image, alt: "", label: s.name, ratio: "1x1" }),
      h("p", { class: "compare__name", text: s.name })
    );
    ROWS.forEach(([labelKey, render], i) => {
      const value = render(s);
      col.append(
        h(
          "div",
          { class: "compare__row" },
          h("span", { class: "compare__label", text: t(labelKey) }),
          h("span", { class: differs[i] ? "compare__value--diff" : "" }, value)
        )
      );
    });
    col.append(h("button", { class: "btn btn--primary btn--sm mt-auto", type: "button", text: t("cta.book"), onclick: () => onBook && onBook(s) }));
    wrap.append(col);
  }
  return wrap;
}
