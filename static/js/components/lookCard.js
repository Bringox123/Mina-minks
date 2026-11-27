// Look card (DESIGN §10.3): 4:5 image, caption on an ink gradient.
import { t } from "../copy.js";
import { h } from "../utils/dom.js";
import { media } from "./media.js";

export function lookCard(look, { onOpen } = {}) {
  return h(
    "button",
    {
      class: "look-card",
      type: "button",
      dataset: { look: look.id },
      "aria-label": `${look.caption}. ${t("looks.cardCta")}`,
      onclick: () => onOpen && onOpen(look),
    },
    media({ src: look.image, alt: "", label: "", ratio: "4x5", tone: look.style === "mega" || look.style === "volume" ? "blush" : "sand" }),
    h(
      "span",
      { class: "look-card__caption", "aria-hidden": "true" },
      h("span", { class: "look-card__name", text: look.caption }),
      h("span", { class: "look-card__cta", text: t("looks.cardCta") })
    )
  );
}
