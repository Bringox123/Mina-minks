// Menu + Compare (DESIGN §11.4) and service detail (#/services/:slug).
import { api } from "../api.js";
import { t } from "../copy.js";
import { compareBar, compareTable } from "../components/compareDrawer.js";
import { lookCard } from "../components/lookCard.js";
import { media } from "../components/media.js";
import { intensityDots, serviceCard } from "../components/serviceCard.js";
import { openSheet } from "../components/sheet.js";
import { showToast } from "../components/toast.js";
import { navigate, setTitle } from "../router.js";
import { getState, loadCatalog, serviceBySlug, subscribe, toggleCompare } from "../store.js";
import { h } from "../utils/dom.js";
import { duration, money, upkeep } from "../utils/format.js";
import { styleFor } from "../chat.js";
import { emptyState, errorState, openChat, pageHead, skeletons } from "./shared.js";

const GROUPS = ["full_set", "refill", "other"];
let unsubscribe = null;
let barHost = null;
let closeCompare = null;

export async function render(root, params, query) {
  if (params.slug) return renderDetail(root, params.slug);
  setTitle(t("services.title"));

  const body = h("div", { class: "stack stack--lg", "aria-busy": "true" }, h("div", { class: "card-grid" }, skeletons(3, "skeleton--card")));
  root.append(
    h(
      "div",
      { class: "container stack stack--lg" },
      pageHead({
        eyebrow: t("services.eyebrow"),
        title: t("services.title"),
        sub: h("button", { class: "link", type: "button", style: { "text-align": "left" }, text: t("services.sub"), onclick: openChat }),
      }),
      body
    )
  );
  barHost = h("div");
  root.append(barHost);

  const book = (s) => navigate(`/book/${s.slug}`);
  const onCompare = (s) => {
    const ok = toggleCompare(s.slug);
    if (!ok) showToast(t("services.compareMax"));
    return ok;
  };

  const load = async () => {
    body.setAttribute("aria-busy", "true");
    try {
      const catalog = await loadCatalog();
      if (!catalog.services.length) {
        body.replaceChildren(emptyState(t("services.empty")));
        return;
      }
      const compare = getState().compare;
      body.replaceChildren(
        ...GROUPS.map((group) => {
          const items = catalog.services.filter((s) => s.group === group);
          if (!items.length) return null;
          return h(
            "section",
            { class: "stack", id: `group-${group}` },
            h("h2", { text: t(`services.group.${group}`) }),
            h(
              "div",
              { class: "card-grid" },
              items.map((s) =>
                serviceCard(s, {
                  onBook: book,
                  onCompare,
                  compareChecked: compare.includes(s.slug),
                  recommended: s.slug === getState().recommendedSlug,
                  headingLevel: 3,
                })
              )
            )
          );
        }).filter(Boolean)
      );
      if (query.focus) {
        const target = document.getElementById(`group-${query.focus}`);
        if (target) requestAnimationFrame(() => target.scrollIntoView({ behavior: "smooth", block: "start" }));
      }
      renderBar();
      if (query.compare && getState().compare.length) openCompare();
    } catch {
      body.replaceChildren(errorState(t("services.error"), load, { whatsappText: t("wa.hello") }));
    }
    body.removeAttribute("aria-busy");
  };

  unsubscribe = subscribe((state, patch) => {
    if ("compare" in patch) renderBar();
  });
  load();
}

function renderBar() {
  if (!barHost) return;
  const count = getState().compare.length;
  barHost.replaceChildren(count ? compareBar(count, openCompare) : "");
  document.getElementById("main").classList.toggle("page--with-bar", count > 0);
}

function openCompare() {
  const services = getState().compare.map(serviceBySlug).filter(Boolean);
  if (!services.length) return;
  closeCompare = openSheet({
    title: t("services.compareTitle"),
    wide: true,
    content: compareTable(services, {
      onBook: (s) => {
        if (closeCompare) closeCompare();
        navigate(`/book/${s.slug}`);
      },
    }),
  });
}

async function renderDetail(root, slug) {
  const wrap = h("div", { class: "container stack stack--lg", "aria-busy": "true" }, h("div", { class: "skeleton skeleton--card" }));
  root.append(wrap);
  let catalog;
  try {
    catalog = await loadCatalog();
  } catch {
    wrap.replaceChildren(errorState(t("services.error"), () => navigate(`/services/${slug}`)));
    return;
  }
  const s = catalog.services.find((x) => x.slug === slug);
  if (!s) {
    setTitle(t("services.notFound"));
    wrap.replaceChildren(
      pageHead({ title: t("services.notFound") }),
      h("a", { class: "btn btn--primary", href: "#/services", text: t("services.title") })
    );
    return;
  }
  setTitle(s.name);
  const fact = (label, value) => h("div", { class: "facts__item" }, h("p", { class: "facts__label", text: label }), h("p", {}, value));
  const looksGrid = h("div", { class: "look-grid" });
  wrap.replaceChildren(
    h("a", { class: "btn btn--ghost", href: "#/services", style: { "align-self": "flex-start" }, text: `← ${t("services.title")}` }),
    h(
      "div",
      { class: "detail-hero" },
      media({ src: s.image, alt: `${s.name} — ${s.tagline || s.category}`, label: s.name, ratio: "4x5", lazy: false }),
      h(
        "div",
        { class: "stack" },
        h("p", { class: "eyebrow", text: s.category }),
        h("h1", { text: s.name }),
        h("p", { class: "lede", text: s.description }),
        h(
          "div",
          { class: "facts" },
          fact(t("services.price"), h("span", { class: "price", text: money(s.price_ghs) })),
          fact(t("services.duration"), duration(s.duration_min)),
          fact(t("services.bestFor"), (s.best_for || []).join(", ") || t("services.none")),
          fact(t("services.upkeep"), upkeep(s.maintenance)),
          fact(t("services.refillEvery"), s.refill_every || t("services.none")),
          fact(t("services.intensity"), intensityDots(s.intensity || 1))
        ),
        h("button", { class: "btn btn--primary btn--block", type: "button", text: t("cta.bookThis"), onclick: () => navigate(`/book/${s.slug}`) })
      )
    ),
    h("section", { class: "stack" }, h("h2", { text: t("services.looksFor") }), looksGrid)
  );
  wrap.removeAttribute("aria-busy");
  const style = styleFor(s);
  if (style) {
    try {
      const { looks } = await api.looks(style);
      // Same style family, this exact set first.
      looks.sort((a, b) => Number(b.service === s.slug) - Number(a.service === s.slug));
      looksGrid.replaceChildren(...looks.map((l) => lookCard(l, { onOpen: () => navigate(`/book/${l.service}`) })));
    } catch {
      looksGrid.replaceChildren();
    }
  } else {
    looksGrid.parentElement.hidden = true;
  }
}

export function destroy() {
  if (unsubscribe) unsubscribe();
  unsubscribe = null;
  barHost = null;
  const main = document.getElementById("main");
  if (main) main.classList.remove("page--with-bar");
}
