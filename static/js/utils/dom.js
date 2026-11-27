// Tiny DOM builder. Text is always set via textContent (never innerHTML), so
// names and AI replies can't inject markup (ARCHITECTURE §11).

/**
 * h("button", {class: "btn", type: "button", onclick: fn, dataset: {start: 600}, aria: {pressed: "true"}}, "Label", child)
 * - Strings/numbers become text nodes. null/false children are skipped. Arrays are flattened.
 * - `text` sets textContent. `html` is deliberately NOT supported.
 */
export function h(tag, props = {}, ...children) {
  const el = document.createElement(tag);
  for (const [key, value] of Object.entries(props || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") el.className = value;
    else if (key === "text") el.textContent = value;
    else if (key === "dataset") Object.assign(el.dataset, value);
    else if (key === "aria") {
      for (const [k, v] of Object.entries(value)) if (v !== null && v !== undefined) el.setAttribute(`aria-${k}`, String(v));
    } else if (key === "style" && typeof value === "object") {
      for (const [k, v] of Object.entries(value)) el.style.setProperty(k, String(v));
    } else if (key.startsWith("on") && typeof value === "function") {
      el.addEventListener(key.slice(2).toLowerCase(), value);
    } else if (value === true) {
      el.setAttribute(key, "");
    } else {
      el.setAttribute(key, String(value));
    }
  }
  append(el, children);
  return el;
}

export function append(parent, children) {
  for (const child of children.flat(Infinity)) {
    if (child === null || child === undefined || child === false) continue;
    parent.append(child instanceof Node ? child : document.createTextNode(String(child)));
  }
  return parent;
}

export function clear(el) {
  while (el.firstChild) el.removeChild(el.firstChild);
  return el;
}

export function replace(el, ...children) {
  clear(el);
  return append(el, children);
}

export const prefersReducedMotion = () => window.matchMedia("(prefers-reduced-motion: reduce)").matches;

export const isLarge = () => window.matchMedia("(min-width: 1024px)").matches;

/** Focusable elements inside a container (for focus traps). */
export function focusables(root) {
  return [...root.querySelectorAll(
    'a[href], button:not([disabled]), input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])'
  )].filter((el) => !el.hasAttribute("hidden") && el.offsetParent !== null);
}

/** Visually hidden live announcement for screen readers. */
let announcer;
export function announce(message, politeness = "polite") {
  if (!announcer) {
    announcer = h("div", { class: "visually-hidden", "aria-live": politeness, "aria-atomic": "true" });
    document.body.append(announcer);
  }
  announcer.setAttribute("aria-live", politeness);
  announcer.textContent = "";
  window.setTimeout(() => { announcer.textContent = message; }, 50);
}
