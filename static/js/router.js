// Hash router (ADR-002). Views export {render(root, params, query), destroy()}.
// On every route change: destroy the old view, render the new one, focus its <h1>
// and update document.title (DESIGN §17).
import { t } from "./copy.js";
import { debugLog } from "./config.js";

const routes = [];
let current = null;
let root = null;
let fallback = null;
let afterRender = () => {};

export function register(pattern, loader) {
  // "/book/:slug" -> /^\/book\/([^/]+)$/ with names ["slug"]
  const names = [];
  const regex = new RegExp(
    "^" + pattern.replace(/\/:([a-zA-Z]+)/g, (_, name) => { names.push(name); return "/([^/]+)"; }) + "/?$"
  );
  routes.push({ pattern, regex, names, loader });
}

export function setFallback(loader) {
  fallback = loader;
}

export function onAfterRender(fn) {
  afterRender = fn;
}

export function parseHash(hash = window.location.hash) {
  const raw = hash.replace(/^#/, "") || "/";
  const [path, queryString = ""] = raw.split("?");
  return { path: path || "/", query: Object.fromEntries(new URLSearchParams(queryString)) };
}

export function match(path) {
  for (const route of routes) {
    const m = route.regex.exec(path);
    if (m) {
      const params = {};
      route.names.forEach((name, i) => { params[name] = decodeURIComponent(m[i + 1]); });
      return { route, params };
    }
  }
  return null;
}

export function navigate(path, { replace = false } = {}) {
  const target = path.startsWith("#") ? path : `#${path}`;
  if (target === window.location.hash) {
    resolve(); // re-render the same route (e.g. "pick another time")
  } else if (replace) {
    window.history.replaceState(null, "", target);
    resolve();
  } else {
    window.location.hash = target;
  }
}

export function setTitle(title) {
  document.title = title ? `${title} · ${t("doc.suffix")}` : `${t("doc.suffix")} · ${t("brand.eyebrow")}`;
}

let renderToken = 0;

async function resolve() {
  const { path, query } = parseHash();
  const found = match(path);
  const loader = found ? found.route.loader : fallback;
  const params = found ? found.params : {};
  const token = ++renderToken;

  if (current && typeof current.destroy === "function") {
    try { current.destroy(); } catch (err) { console.error(err); }
  }
  current = null;

  const view = await loader();
  if (token !== renderToken) return; // a newer navigation won

  root.replaceChildren();
  root.classList.remove("view-enter");
  void root.offsetWidth; // restart the enter animation
  root.classList.add("view-enter");
  current = view;
  debugLog("route", path, params, query);
  await view.render(root, params, query);
  if (token !== renderToken) return;

  window.scrollTo({ top: 0 });
  const heading = root.querySelector("h1");
  if (heading) {
    heading.setAttribute("tabindex", "-1");
    heading.focus({ preventScroll: true });
  }
  afterRender(path);
}

export function start(container) {
  root = container;
  window.addEventListener("hashchange", resolve);
  resolve();
}
