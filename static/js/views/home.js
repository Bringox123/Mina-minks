// Home (DESIGN §11.2): two doors in (AI or browse) + a fast lane for returning clients.
import { t } from "../copy.js";
import { icon } from "../components/icons.js";
import { media } from "../components/media.js";
import { serviceCard } from "../components/serviceCard.js";
import { navigate, setTitle } from "../router.js";
import { loadCatalog } from "../store.js";
import { h } from "../utils/dom.js";
import { errorState, openChat, skeletons } from "./shared.js";

const POPULAR = ["mm-classic", "hybrid", "volume"];

function heroMedia() {
  const el = media({ src: "/static/img/hero.jpg", alt: t("hero.alt"), position: "center 35%", ratio: "4x5", tone: "dark", lazy: false });
  el.classList.add("hero__media");
  return el;
}

export async function render(root) {
  setTitle("");
  const popular = h("div", { class: "scroll-row", "aria-busy": "true" }, skeletons(3, "skeleton--card"));

  root.append(
    h(
      "section",
      { class: "hero on-dark" },
      h(
        "div",
        { class: "container hero__inner" },
        heroMedia(),
        h(
          "div",
          { class: "stack stack--lg" },
          h("p", { class: "eyebrow eyebrow--on-dark", text: t("brand.eyebrow") }),
          h("h1", { class: "hero__title", text: t("hero.title") }),
          h("p", { class: "lede", text: t("hero.sub") }),
          h(
            "div",
            { class: "hero__actions" },
            h("button", { class: "btn btn--accent", type: "button", onclick: openChat }, icon("sparkle", 20), t("cta.findLook")),
            h("a", { class: "btn btn--secondary btn--secondary-light", href: "#/looks", text: t("cta.seeLooks") })
          )
        )
      )
    ),
    h(
      "section",
      { class: "section" },
      h(
        "div",
        { class: "container stack stack--lg" },
        h("h2", { text: t("home.how") }),
        h(
          "ol",
          { class: "steps" },
          [1, 2, 3].map((n) =>
            h(
              "li",
              { class: "steps__item" },
              h("span", { class: "steps__num", "aria-hidden": "true", text: n }),
              h("div", {}, h("h3", { text: t(`home.step${n}`) }), h("p", { class: "text-muted text-small", text: t(`home.step${n}.sub`) }))
            )
          )
        )
      )
    ),
    h("section", { class: "section", style: { "padding-top": "0" } }, h("div", { class: "container stack" }, h("h2", { text: t("home.popular") }), popular)),
    h(
      "section",
      { class: "section section--sand" },
      h(
        "div",
        { class: "container banner-cta", style: { background: "transparent", padding: "0" } },
        h("div", { class: "stack stack--sm" }, h("h2", { text: t("home.returning") }), h("p", { class: "text-muted", text: t("home.returning.sub") })),
        h("a", { class: "btn btn--primary", href: "#/services?focus=refill" }, t("cta.refill"), icon("arrow-right", 18))
      )
    )
  );

  const load = async () => {
    try {
      const catalog = await loadCatalog();
      const services = POPULAR.map((slug) => catalog.services.find((s) => s.slug === slug)).filter(Boolean);
      popular.replaceChildren(...services.map((s) => serviceCard(s, { onBook: () => navigate(`/book/${s.slug}`) })));
    } catch {
      popular.replaceChildren(errorState(t("services.error"), load));
    }
    popular.removeAttribute("aria-busy");
  };
  load();
}

export function destroy() {}
