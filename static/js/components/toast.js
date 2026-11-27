// Toasts (DESIGN §10.11). role="status"; auto-dismiss after 5s unless they carry actions.
import { t } from "../copy.js";
import { h } from "../utils/dom.js";
import { icon } from "./icons.js";

const AUTO_DISMISS_MS = 5000;

function container() {
  let el = document.getElementById("toasts");
  if (!el) {
    el = h("div", { id: "toasts", class: "toasts" });
    document.body.append(el);
  }
  return el;
}

/**
 * showToast("Saved") or showToast(msg, {actions: [{label, onClick}], timeout, keep})
 * Returns dismiss().
 */
export function showToast(message, { actions = [], timeout, keep = false } = {}) {
  const toast = h("div", { class: "toast", role: "status" });
  const dismiss = () => {
    if (!toast.isConnected) return;
    toast.classList.add("toast--leaving");
    window.setTimeout(() => toast.remove(), 240);
  };
  toast.append(
    h(
      "div",
      { class: "toast__row" },
      h("span", { text: message }),
      h("button", { class: "toast__close", type: "button", "aria-label": t("toast.dismiss"), onclick: dismiss }, icon("x", 16))
    )
  );
  if (actions.length) {
    const row = h("div", { class: "toast__actions" });
    for (const action of actions) {
      row.append(
        h("button", {
          class: "toast__action",
          type: "button",
          text: action.label,
          onclick: () => {
            dismiss();
            action.onClick();
          },
        })
      );
    }
    toast.append(row);
  }
  container().append(toast);
  const ms = timeout ?? (actions.length && keep ? null : actions.length ? 10000 : AUTO_DISMISS_MS);
  if (ms) window.setTimeout(dismiss, ms);
  return dismiss;
}
