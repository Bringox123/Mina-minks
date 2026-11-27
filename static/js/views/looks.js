// Lookbook (DESIGN §11.3): style chips, 4:5 cards, sheet with "Book this look".
import { api } from "../api.js";
import { t } from "../copy.js";
import { chipRow } from "../components/chips.js";
import { lookCard } from "../components/lookCard.js";
import { media } from "../components/media.js";
import { openSheet } from "../components/sheet.js";
import { navigate, setTitle } from "../router.js";
import { h } from "../utils/dom.js";
import { emptyState, errorState, openChat, pageHead, skeletons } from "./shared.js";

const STYLES = ["", "classic", "hybrid", "wet", "volume", "mega"];
let request = 0;

export async function render(root, params, query) {
  setTitle(t("looks.title"));
  const style = STYLES.includes(query.style || "") ? query.style || "" : "";
  const grid = h("div", { class: "look-grid", "aria-busy": "true" }, skeletons(8, "skeleton--look"));
  const nudge = h(
    "div",
    { class: "banner-cta", hidden: true },
    h("p", { text: t("looks.nudge") }),
    h("button", { class: "btn btn--primary btn--sm", type: "button", text: t("cta.findLook"), onclick: openChat })
  );

  const chips = chipRow(
    STYLES.map((value) => ({ value, label: t(value ? `looks.${value}` : "looks.all") })),
    style,
    (value) => {
      window.history.replaceState(null, "", value ? `#/looks?style=${value}` : "#/looks");
      load(value);
    },
    { label: t("looks.title") }
  );

  root.append(
    h(
      "div",
      { class: "container stack stack--lg" },
      pageHead({ eyebrow: t("looks.eyebrow"), title: t("looks.title"), sub: h("p", { class: "text-muted text-small", text: t("looks.placeholder") }) }),
      chips,
      grid,
      nudge
    )
  );

  async function load(value) {
    const mine = ++request;
    grid.setAttribute("aria-busy", "true");
    grid.replaceChildren(...skeletons(8, "skeleton--look"));
    try {
      const { looks } = await api.looks(value);
      if (mine !== request) return;
      if (!looks.length) {
        grid.replaceChildren(emptyState(t("looks.empty"), h("button", { class: "btn btn--primary btn--sm", type: "button", text: t("cta.findLook"), onclick: openChat })));
      } else {
        grid.replaceChildren(...looks.map((look) => lookCard(look, { onOpen: openLook })));
      }
      nudge.hidden = looks.length < 6;
    } catch {
      if (mine === request) grid.replaceChildren(errorState(t("looks.error"), () => load(value)));
    }
    grid.removeAttribute("aria-busy");
  }
  load(style);
}

function openLook(look) {
  let close = () => {};
  const content = h(
    "div",
    { class: "stack" },
    media({ src: look.image, alt: look.alt, label: look.caption, ratio: "4x5" }),
    h("p", { class: "text-muted", text: look.alt }),
    h(
      "div",
      { class: "cluster" },
      h("button", { class: "btn btn--primary", type: "button", text: t("cta.bookLook"), onclick: () => { close(); navigate(`/book/${look.service}`); } }),
      h("a", { class: "btn btn--ghost", href: `#/services/${look.service}`, text: t("cta.seeService"), onclick: () => close() })
    )
  );
  close = openSheet({ title: look.caption, content });
}

export function destroy() {
  request++;
}
