// Images and the intentional-looking placeholder (DESIGN §8.2–8.3).
import { h } from "../utils/dom.js";
import { eyeIllustration } from "./icons.js";

/**
 * A real image if `src` is set, otherwise a sand block with a thin-line eye and the style name.
 * ratio: "1x1" | "4x5"; tone: "sand" | "blush" | "dark"
 */
export function media({ src = "", alt = "", label = "", ratio = "1x1", tone = "sand", lazy = true } = {}) {
  if (src) {
    const [w, hgt] = ratio === "4x5" ? [800, 1000] : [800, 800];
    return h("img", {
      class: `ph ph--${ratio}`,
      src,
      alt,
      width: w,
      height: hgt,
      loading: lazy ? "lazy" : "eager",
      decoding: "async",
      style: { "object-fit": "cover" },
    });
  }
  const toneClass = tone === "sand" ? "" : ` ph--${tone}`;
  return h(
    "div",
    { class: `ph ph--${ratio}${toneClass}`, role: alt ? "img" : null, "aria-label": alt || null },
    eyeIllustration(),
    label ? h("span", { class: "ph__label", "aria-hidden": "true", text: label }) : null
  );
}
