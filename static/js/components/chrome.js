// Global navigation, footer and banners (DESIGN §11.1, §15). Pure builders.
import { t } from "../copy.js";
import { h } from "../utils/dom.js";
import { toLabel } from "../utils/time.js";
import { icon } from "./icons.js";

export const NAV = [
  { key: "nav.looks", href: "#/looks" },
  { key: "nav.services", href: "#/services" },
  { key: "nav.consult", action: "chat" },
  { key: "nav.myBooking", href: "#/my-booking" },
];

/** onAction(name) for "chat" | "menu" */
export function siteHeader({ onAction }) {
  const links = h("nav", { class: "site-header__links", "aria-label": t("nav.menuTitle") });
  for (const item of NAV) {
    links.append(
      item.href
        ? h("a", { class: "nav-link", href: item.href, dataset: { nav: item.href }, text: t(item.key) })
        : h("button", { class: "nav-link", type: "button", text: t(item.key), onclick: () => onAction(item.action) })
    );
  }
  links.append(h("a", { class: "btn btn--accent btn--sm", href: "#/services", text: t("nav.bookNow") }));

  return h(
    "header",
    { class: "site-header on-dark" },
    h(
      "div",
      { class: "container site-header__inner" },
      h("a", { class: "wordmark", href: "#/", text: t("brand.name") }),
      links,
      h(
        "button",
        { class: "site-header__menu-btn", type: "button", "aria-label": t("nav.menu"), "aria-haspopup": "dialog", onclick: () => onAction("menu") },
        icon("menu", 24)
      )
    )
  );
}

/** Content for the mobile menu sheet. */
export function menuList({ aftercareHref, onAction }) {
  const items = [
    ...NAV,
    { key: "nav.aftercare", href: aftercareHref },
    { key: "nav.contact", action: "contact" },
  ];
  const list = h("ul", { class: "menu-sheet__list" });
  for (const item of items) {
    list.append(
      h(
        "li",
        {},
        item.href
          ? h("a", { class: "menu-sheet__link", href: item.href, text: t(item.key), onclick: () => onAction("close") })
          : h("button", { class: "menu-sheet__link w-full", type: "button", style: { "text-align": "left" }, text: t(item.key), onclick: () => onAction(item.action) })
      )
    );
  }
  list.append(h("li", {}, h("a", { class: "btn btn--primary btn--block", href: "#/services", style: { "margin-top": "16px" }, text: t("nav.bookNow"), onclick: () => onAction("close") })));
  return list;
}

/** hours: [{name, open_min, close_min}] from /api/services (may be null while loading). */
export function siteFooter({ whatsappHref, phone, email, hours, onPolicies, demoHref }) {
  const hoursList = h("ul", { class: "stack stack--sm site-footer__muted" });
  if (hours) {
    // Group consecutive days with identical hours: "Tue–Sat 09:00–18:00".
    const order = [1, 2, 3, 4, 5, 6, 0];
    const rows = [];
    for (const wd of order) {
      const d = hours.find((x) => x.weekday === wd);
      if (!d) continue;
      const value = d.open_min === null ? t("footer.closed") : `${toLabel(d.open_min)}–${toLabel(d.close_min)}`;
      const last = rows[rows.length - 1];
      if (last && last.value === value) last.to = d.name.slice(0, 3);
      else rows.push({ from: d.name.slice(0, 3), to: null, value });
    }
    for (const r of rows) hoursList.append(h("li", { class: "tabular", text: `${r.from}${r.to ? `–${r.to}` : ""}  ${r.value}` }));
  }
  return h(
    "footer",
    { class: "site-footer on-dark", id: "contact" },
    h(
      "div",
      { class: "container" },
      h(
        "div",
        { class: "site-footer__grid" },
        h(
          "div",
          { class: "stack stack--sm" },
          h("p", { class: "wordmark", text: t("brand.name") }),
          h("p", { class: "site-footer__muted", text: t("brand.eyebrow") })
        ),
        h(
          "div",
          { class: "stack stack--sm" },
          h("h2", { class: "site-footer__heading", text: t("footer.contact") }),
          h("a", { href: whatsappHref, target: "_blank", rel: "noopener", text: t("cta.whatsapp") }),
          phone ? h("a", { href: `tel:${phone.replace(/\s+/g, "")}`, text: phone }) : null,
          email ? h("a", { href: `mailto:${email}`, text: email }) : null
        ),
        h(
          "div",
          { class: "stack stack--sm" },
          h("h2", { class: "site-footer__heading", text: t("footer.hours") }),
          hoursList,
          h("button", { class: "link", type: "button", style: { "text-align": "left" }, text: t("footer.policiesLink"), onclick: onPolicies })
        )
      ),
      h(
        "p",
        { class: "site-footer__sample" },
        t("footer.sample"),
        " ",
        h("a", { href: demoHref, target: "_blank", rel: "noopener", text: t("footer.demo") }),
        " · ",
        h("a", { href: "/studio/", text: t("footer.studio") })
      )
    )
  );
}

export function policyList(policies) {
  const list = h("ul", { class: "policy__list", style: { padding: "0" } });
  for (const p of policies || []) list.append(h("li", {}, h("strong", { text: p.title }), p.text));
  return list;
}

export function offlineBanner() {
  return h("div", { class: "offline-banner", role: "status", hidden: true, text: t("offline.banner") });
}

export function demoBadge(label) {
  return h("span", { class: "badge badge--demo", "aria-hidden": "true", text: t("demo.client", { name: label }) });
}

export function chatLauncher(onClick) {
  return h(
    "button",
    { class: "chat-launcher", type: "button", "aria-label": t("chat.launcher"), "aria-haspopup": "dialog", onclick: onClick },
    icon("sparkle", 26),
    h("span", { class: "chat-launcher__tip", "aria-hidden": "true", text: t("chat.launcher") })
  );
}
