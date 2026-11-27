// Bottom sheet (sm) / centred modal (lg) (DESIGN §10.12).
// Focus is trapped inside; Esc and the overlay close it; focus returns to the trigger.
import { t } from "../copy.js";
import { focusables, h } from "../utils/dom.js";
import { icon } from "./icons.js";

let openCount = 0;

/** openSheet({title, content: Node, wide, onClose}) -> close() */
export function openSheet({ title, content, wide = false, onClose } = {}) {
  const trigger = document.activeElement;
  const titleId = `sheet-title-${Math.random().toString(36).slice(2, 7)}`;
  const closeBtn = h("button", { class: "icon-btn", type: "button", "aria-label": t("nav.close") }, icon("x", 20));
  const panel = h(
    "div",
    { class: `sheet${wide ? " sheet--wide" : ""}`, role: "dialog", "aria-modal": "true", "aria-labelledby": titleId },
    h("div", { class: "sheet__handle", "aria-hidden": "true" }),
    h("div", { class: "sheet__header" }, h("h2", { class: "sheet__title", id: titleId, text: title }), closeBtn),
    content
  );
  const overlay = h("div", { class: "sheet-overlay" }, panel);

  let closed = false;
  const close = () => {
    if (closed) return;
    closed = true;
    overlay.remove();
    document.removeEventListener("keydown", onKey, true);
    openCount -= 1;
    if (openCount === 0) document.body.style.removeProperty("overflow");
    if (trigger && typeof trigger.focus === "function" && trigger.isConnected) trigger.focus();
    if (onClose) onClose();
  };
  const onKey = (e) => {
    if (e.key === "Escape") {
      e.stopPropagation();
      close();
    } else if (e.key === "Tab") {
      const items = focusables(panel);
      if (!items.length) return;
      const first = items[0];
      const last = items[items.length - 1];
      if (e.shiftKey && document.activeElement === first) {
        e.preventDefault();
        last.focus();
      } else if (!e.shiftKey && document.activeElement === last) {
        e.preventDefault();
        first.focus();
      }
    }
  };
  closeBtn.addEventListener("click", close);
  overlay.addEventListener("click", (e) => {
    if (e.target === overlay) close();
  });
  document.addEventListener("keydown", onKey, true);
  document.body.append(overlay);
  openCount += 1;
  document.body.style.overflow = "hidden";
  const firstFocusable = focusables(panel).find((el) => el !== closeBtn) || closeBtn;
  firstFocusable.focus();
  return close;
}
