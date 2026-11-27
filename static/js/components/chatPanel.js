// AI consultant panel (DESIGN §12). Pure: renders a chat state, reports intents via callbacks.
// AI and user text go in with textContent only (bubbles use white-space: pre-wrap).
import { t } from "../copy.js";
import { h, replace } from "../utils/dom.js";
import { actionChips } from "./chips.js";
import { icon } from "./icons.js";
import { serviceCard } from "./serviceCard.js";

/**
 * chatPanel({variant: "floating"|"page", onSend, onChip, onClose, onBook, onLooks, onCompare, onRetry})
 * -> {el, update(chat), focusInput()}
 */
export function chatPanel(opts) {
  const { variant = "floating", onSend, onChip, onClose, onBook, onLooks, onCompare, onRetry } = opts;
  const titleId = `chat-title-${variant}`;

  const modePill = h("span", { class: "chat__mode", hidden: true, text: t("chat.offline") });
  const header = h(
    "div",
    { class: "chat__header on-dark" },
    h(
      "div",
      { class: "stack stack--sm" },
      variant === "page"
        ? h("h1", { class: "chat__title", id: titleId }, icon("sparkle", 20), t("chat.title"))
        : h("h2", { class: "chat__title", id: titleId }, icon("sparkle", 20), t("chat.title")),
      h("p", { class: "chat__sub", text: t("chat.sub") }),
      modePill
    ),
    onClose
      ? h("button", { class: "icon-btn", type: "button", "aria-label": t("chat.close"), onclick: onClose }, icon("x", 22))
      : null
  );

  const log = h("div", { class: "chat__log", role: "log", "aria-live": "polite", "aria-relevant": "additions", tabindex: "0", "aria-labelledby": titleId });
  const newPill = h("button", { class: "chip chip--gold chat__new", type: "button", hidden: true, text: t("chat.newMessage") });
  newPill.addEventListener("click", () => {
    log.scrollTop = log.scrollHeight;
    newPill.hidden = true;
  });

  const input = h("input", {
    class: "chat__input",
    type: "text",
    autocomplete: "off",
    maxlength: "500",
    placeholder: t("chat.placeholder"),
    "aria-label": t("chat.inputLabel"),
  });
  const send = h("button", { class: "chat__send", type: "submit", "aria-label": t("chat.send") }, icon("send", 20));
  const form = h("form", { class: "chat__form" }, input, send);
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text || send.disabled) return;
    input.value = "";
    onSend(text);
  });

  const el = h(
    "section",
    {
      class: `chat chat--${variant}`,
      role: variant === "floating" ? "dialog" : "region",
      "aria-labelledby": titleId,
      "aria-modal": variant === "floating" ? "false" : null,
    },
    header,
    log,
    form
  );

  let renderedCount = 0;

  function update(chat) {
    const nearBottom = log.scrollHeight - log.scrollTop - log.clientHeight < 80;
    modePill.hidden = chat.mode !== "quick-match";
    input.disabled = chat.pending;
    send.disabled = chat.pending;
    send.setAttribute("aria-busy", String(chat.pending));

    const nodes = [];
    chat.messages.forEach((m, i) => {
      const isLast = i === chat.messages.length - 1;
      if (m.role === "user") {
        nodes.push(h("p", { class: "bubble bubble--user" }, h("span", { class: "visually-hidden", text: `${t("chat.youSaid")}: ` }), m.content));
        return;
      }
      if (m.role === "system") {
        nodes.push(
          h(
            "p",
            { class: "chat__system", role: "alert" },
            icon("wifi", 16),
            m.content,
            isLast && onRetry ? h("button", { class: "btn btn--ghost btn--sm", type: "button", text: t("cta.retry"), onclick: onRetry }) : null
          )
        );
        return;
      }
      nodes.push(h("p", { class: "bubble bubble--ai" }, h("span", { class: "visually-hidden", text: `${t("chat.aiSaid")}: ` }), m.content));
      const rec = m.response && m.response.recommendation;
      if (rec && rec.service) {
        nodes.push(
          h(
            "div",
            { class: "chat__card" },
            serviceCard(rec.service, {
              variant: "compact",
              recommended: true,
              reason: rec.reason,
              headingLevel: 3,
              onBook: () => onBook(rec.service.slug),
              onLooks: () => onLooks(rec.service),
            }),
            rec.alternative_service
              ? h("button", {
                  class: "btn btn--ghost btn--sm",
                  type: "button",
                  text: t("chat.alternative", { name: rec.alternative_service.name }),
                  onclick: () => onCompare(rec.service.slug, rec.alternative_service.slug),
                })
              : null
          )
        );
      }
      if (isLast && !chat.pending) {
        const replies = (m.response && m.response.quick_replies) || [];
        if (replies.length) nodes.push(actionChips(replies, (text) => onChip(text)));
        const progress = m.response && m.response.progress;
        if (progress && progress.step) nodes.push(h("p", { class: "chat__progress", text: t("chat.progress", progress) }));
      }
    });
    if (chat.pending) {
      nodes.push(h("div", { class: "typing", role: "status", "aria-label": t("chat.typing") }, h("span"), h("span"), h("span")));
    }
    nodes.push(newPill);
    replace(log, nodes);

    const grew = chat.messages.length > renderedCount;
    renderedCount = chat.messages.length;
    if (nearBottom || !grew) {
      log.scrollTop = log.scrollHeight;
      newPill.hidden = true;
    } else {
      newPill.hidden = false;
    }
  }

  return { el, update, focusInput: () => input.focus() };
}
