// Boot: chrome, router, floating chat, offline handling.
import * as chat from "./chat.js";
import { config } from "./config.js";
import { t } from "./copy.js";
import { chatPanel } from "./components/chatPanel.js";
import {
  chatLauncher,
  demoBadge,
  menuList,
  offlineBanner,
  policyList,
  siteFooter,
  siteHeader,
} from "./components/chrome.js";
import { openSheet } from "./components/sheet.js";
import { showToast } from "./components/toast.js";
import { navigate, onAfterRender, parseHash, register, setFallback, start } from "./router.js";
import { getState, loadCatalog, setState, subscribe } from "./store.js";
import { h, isLarge } from "./utils/dom.js";
import { whatsappLink } from "./utils/format.js";

// Routes (ARCHITECTURE §5.3). Order matters: /book/details before /book/:slug.
register("/", () => import("./views/home.js"));
register("/looks", () => import("./views/looks.js"));
register("/services", () => import("./views/services.js"));
register("/services/:slug", () => import("./views/services.js"));
register("/consult", () => import("./views/consult.js"));
register("/book/details", () => import("./views/details.js"));
register("/book/:slug", () => import("./views/timetable.js"));
register("/booking/:ref", () => import("./views/confirm.js"));
register("/aftercare/:ref", () => import("./views/aftercare.js"));
register("/aftercare", () => import("./views/aftercare.js"));
register("/my-booking", () => import("./views/lookup.js"));
setFallback(() => import("./views/notFound.js"));

const top = document.getElementById("app-chrome-top");
const bottom = document.getElementById("app-chrome-bottom");
const main = document.getElementById("main");

// Theme colour from the token (keeps raw hex out of templates/JS).
const ink = getComputedStyle(document.documentElement).getPropertyValue("--color-ink").trim();
if (ink) document.head.append(h("meta", { name: "theme-color", content: ink }));

// ---------------------------------------------------------------- floating chat
let floating = null;

function openChat() {
  if (parseHash().path === "/consult") return;
  chat.ensureGreeting();
  if (!floating) {
    floating = chatPanel({
      variant: "floating",
      onSend: (text) => chat.send(text),
      onChip: async (text) => {
        if ((await chat.handleChip(text)) && !isLarge()) closeChat();
      },
      onClose: () => closeChat(),
      onBook: (slug) => {
        navigate(`/book/${slug}`);
        if (!isLarge()) closeChat();
      },
      onLooks: (service) => {
        const style = chat.styleFor(service);
        navigate(style ? `/looks?style=${style}` : "/looks");
        if (!isLarge()) closeChat();
      },
      onCompare: (a, b) => {
        setState({ compare: [a, b] });
        navigate("/services?compare=1");
        if (!isLarge()) closeChat();
      },
      onRetry: () => chat.retry(),
    });
    floating.el.addEventListener("keydown", (e) => {
      if (e.key === "Escape") closeChat();
    });
  }
  document.body.append(floating.el);
  floating.update(getState().chat);
  setState({ chat: { ...getState().chat, open: true } });
  launcher.hidden = true;
  floating.focusInput();
}

function closeChat({ restoreFocus = true } = {}) {
  if (floating) floating.el.remove();
  setState({ chat: { ...getState().chat, open: false } });
  launcher.hidden = parseHash().path === "/consult";
  if (restoreFocus && !launcher.hidden) launcher.focus();
}

subscribe((state, patch) => {
  if ("chat" in patch && floating && floating.el.isConnected) floating.update(state.chat);
});

const launcher = chatLauncher(openChat);
// Views ask for the chat with an event, so they don't import main.js.
document.addEventListener("mm:open-chat", openChat);

// ---------------------------------------------------------------- chrome
let menuClose = null;

function aftercareHref() {
  const last = getState().lastBooking;
  return last ? `#/aftercare/${last.reference}` : "#/my-booking";
}

function onAction(action) {
  if (action === "chat") {
    if (menuClose) menuClose();
    openChat();
  } else if (action === "menu") {
    menuClose = openSheet({ title: t("nav.menuTitle"), content: menuList({ aftercareHref: aftercareHref(), onAction }) });
  } else if (action === "close") {
    if (menuClose) menuClose();
  } else if (action === "contact") {
    if (menuClose) menuClose();
    document.getElementById("contact").scrollIntoView({ behavior: "smooth" });
  }
}

function showPolicies() {
  loadCatalog()
    .then((catalog) => openSheet({ title: t("details.policies"), content: policyList(catalog.policies) }))
    .catch(() => showToast(t("error.network")));
}

const skip = h("a", { class: "skip-link", href: "#main", text: t("skip") });
// Hash routing owns "#...": handle the skip link without changing the URL.
skip.addEventListener("click", (e) => {
  e.preventDefault();
  main.focus();
});

const banner = offlineBanner();
top.append(skip, banner, siteHeader({ onAction }));
if (config.clientLabel) top.append(demoBadge(config.clientLabel));

const demoUrl = `${window.location.pathname}?as=B#/`;
function renderFooter(hours) {
  bottom.replaceChildren(
    siteFooter({
      whatsappHref: whatsappLink(config.whatsapp, t("wa.hello")),
      phone: config.phone,
      email: config.email,
      hours,
      onPolicies: showPolicies,
      demoHref: demoUrl,
    }),
    launcher
  );
}
renderFooter(null);
loadCatalog().then((c) => renderFooter(c.hours)).catch(() => {});

// ---------------------------------------------------------------- offline (DESIGN §15)
function setOnline(online) {
  banner.hidden = online;
  setState({ online });
}
window.addEventListener("offline", () => setOnline(false));
window.addEventListener("online", () => {
  setOnline(true);
  showToast(t("online.back"));
});
setOnline(navigator.onLine);

// ---------------------------------------------------------------- routing
onAfterRender((path) => {
  for (const link of top.querySelectorAll("[data-nav]")) {
    const active = path === link.dataset.nav.slice(1) || path.startsWith(`${link.dataset.nav.slice(1)}/`);
    if (active) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  launcher.hidden = path === "/consult" || Boolean(getState().chat.open);
  if (path === "/consult" && floating && floating.el.isConnected) closeChat({ restoreFocus: false });
});

start(main);
