// Images and the intentional-looking placeholder (DESIGN §8.2–8.3).
import { h } from "../utils/dom.js";
import { eyeIllustration } from "./icons.js";

function placeholder({ alt = "", label = "", ratio = "1x1", tone = "sand" } = {}) {
  const toneClass = tone === "sand" ? "" : ` ph--${tone}`;
  return h(
    "div",
    { class: `ph ph--${ratio}${toneClass}`, role: alt ? "img" : null, "aria-label": alt || null },
    eyeIllustration(),
    label ? h("span", { class: "ph__label", "aria-hidden": "true", text: label }) : null
  );
}

/**
 * A real image if `src` is set, otherwise a sand block with a thin-line eye and the style name.
 * ratio: "1x1" | "4x5"; tone: "sand" | "blush" | "dark"; position: CSS object-position value
 */
export function media({ src = "", alt = "", label = "", ratio = "1x1", tone = "sand", lazy = true, position = "center" } = {}) {
  if (src) {
    const [w, hgt] = ratio === "4x5" ? [800, 1000] : [800, 800];
    const img = h("img", {
      class: `ph ph--${ratio}`,
      src,
      alt,
      width: w,
      height: hgt,
      loading: lazy ? "lazy" : "eager",
      decoding: "async",
      style: { "object-fit": "cover", "object-position": position },
    });
    img.addEventListener(
      "error",
      () => {
        const fallback = placeholder({ alt, label, ratio, tone });
        for (const cls of img.classList) {
          if (cls !== "ph" && !cls.startsWith("ph--")) fallback.classList.add(cls);
        }
        img.replaceWith(fallback);
      },
      { once: true }
    );
    return img;
  }
  return placeholder({ alt, label, ratio, tone });
}
