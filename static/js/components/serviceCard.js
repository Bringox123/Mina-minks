// Service card (DESIGN §10.2). Used in the menu AND in chat (--compact --recommended).
// Pure: data + callbacks in, element out. Never imports api/store.
import { t } from "../copy.js";
import { h } from "../utils/dom.js";
import { duration, money } from "../utils/format.js";
import { media } from "./media.js";

export function intensityDots(level) {
  const dots = [];
  for (let i = 1; i <= 5; i++) dots.push(h("span", { class: `intensity__dot${i <= level ? " intensity__dot--on" : ""}` }));
  return h(
    "span",
    { class: "intensity" },
    h("span", { class: "intensity__dots", "aria-hidden": "true" }, dots),
    h("span", { text: t("services.intensityText", { n: level }) })
  );
}

/**
 * service: {slug, name, category, tagline, price_ghs, duration_min, intensity, image}
 * opts: {variant: "default"|"compact", recommended, compareChecked, onBook, onCompare, onLooks, reason, headingLevel}
 */
export function serviceCard(service, opts = {}) {
  const {
    variant = "default",
    recommended = false,
    compareChecked = false,
    onBook,
    onCompare,
    onLooks,
    reason = "",
    headingLevel = 3,
    detailHref = `#/services/${service.slug}`,
  } = opts;
  const compact = variant === "compact";
  const classes = ["service-card"];
  if (compact) classes.push("service-card--compact");
  if (recommended) classes.push("service-card--recommended");

  const titleId = `svc-${service.slug}-${Math.random().toString(36).slice(2, 7)}`;
  const actions = h("div", { class: "service-card__actions" });
  if (onBook) {
    actions.append(
      h("button", {
        class: `btn ${compact ? "btn--primary btn--sm" : "btn--primary btn--sm"}`,
        type: "button",
        text: compact ? t("cta.bookThis") : t("cta.book"),
        "aria-describedby": titleId,
        onclick: () => onBook(service),
      })
    );
  }
  if (onLooks) {
    actions.append(h("button", { class: "btn btn--ghost btn--sm", type: "button", text: t("cta.seeLooks"), onclick: () => onLooks(service) }));
  }
  if (onCompare) {
    const input = h("input", {
      type: "checkbox",
      checked: compareChecked,
      "aria-label": t("services.compareLabel", { name: service.name }),
      onchange: (e) => {
        const ok = onCompare(service, e.target.checked);
        if (ok === false) e.target.checked = !e.target.checked;
      },
    });
    actions.append(h("label", { class: "compare-toggle" }, input, h("span", { "aria-hidden": "true", text: t("cta.compare") })));
  }

  const eyebrowEl = h("p", { class: "eyebrow", text: service.category });
  const titleEl = h(
    `h${headingLevel}`,
    { class: "service-card__title", id: titleId },
    compact ? service.name : h("a", { href: detailHref, text: service.name })
  );
  const headerNodes =
    compact && service.image
      ? [
          h(
            "div",
            { class: "service-card__head" },
            h("div", { class: "service-card__thumb" }, media({ src: service.image, alt: "", ratio: "1x1" })),
            h("div", {}, eyebrowEl, titleEl)
          ),
        ]
      : [
          compact
            ? null
            : h("div", { class: "service-card__media" }, media({ src: service.image, alt: "", label: service.name, ratio: "1x1" })),
          eyebrowEl,
          titleEl,
        ];

  return h(
    "article",
    { class: classes.join(" "), "aria-labelledby": titleId },
    recommended ? h("span", { class: "service-card__ribbon", text: t("timetable.recommended") }) : null,
    ...headerNodes,
    service.tagline ? h("p", { class: "service-card__tagline", text: reason || service.tagline }) : null,
    h(
      "p",
      { class: "service-card__meta" },
      h("span", { class: "price", text: money(service.price_ghs) }),
      h("span", { "aria-hidden": "true", text: "·" }),
      h("span", { class: "tabular", text: duration(service.duration_min) })
    ),
    compact ? null : intensityDots(service.intensity || 1),
    actions
  );
}
