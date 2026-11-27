// Small view-level helpers shared by several pages.
import { config } from "../config.js";
import { t } from "../copy.js";
import { icon } from "../components/icons.js";
import { h } from "../utils/dom.js";
import { whatsappLink } from "../utils/format.js";

export const OPEN_CHAT_EVENT = "mm:open-chat";

export function openChat() {
  document.dispatchEvent(new CustomEvent(OPEN_CHAT_EVENT));
}

export function pageHead({ eyebrow, title, sub, back }) {
  return h(
    "header",
    { class: "page-head" },
    back || null,
    eyebrow ? h("p", { class: "eyebrow", text: eyebrow }) : null,
    h("h1", { text: title }),
    sub || null
  );
}

export function errorState(message, onRetry, { whatsappText } = {}) {
  return h(
    "div",
    { class: "empty-state error-state", role: "alert" },
    h("p", { class: "empty-state__title", text: message }),
    h(
      "div",
      { class: "cluster" },
      onRetry ? h("button", { class: "btn btn--primary btn--sm", type: "button", text: t("cta.retry"), onclick: onRetry }) : null,
      whatsappText
        ? h("a", { class: "btn btn--secondary btn--sm", href: whatsappLink(config.whatsapp, whatsappText), target: "_blank", rel: "noopener" }, icon("whatsapp", 18), t("cta.whatsapp"))
        : null
    )
  );
}

export function emptyState(message, action) {
  return h("div", { class: "empty-state" }, h("p", { class: "empty-state__title", text: message }), action || null);
}

export function skeletons(count, className) {
  return Array.from({ length: count }, () => h("div", { class: `skeleton ${className}`, "aria-hidden": "true" }));
}

export function loadingScreen(text) {
  return h("div", { class: "loading-screen", role: "status", "aria-live": "assertive" }, h("div", { class: "spinner" }), h("p", { text }));
}

export function backButton(onClick, label = t("cta.back")) {
  return h("button", { class: "btn btn--ghost", type: "button", onclick: onClick }, icon("arrow-left", 18), label);
}
