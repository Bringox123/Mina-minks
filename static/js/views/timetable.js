// Timetable #/book/:slug (DESIGN §11.6, §13; IMPLEMENTATION §9.4).
//
// Double-booking prevention, client side (the server's slot-block claim is the real guarantee):
//   L1 render     - taken/too-soon slots are disabled buttons, struck through and labelled.
//   L2 selection  - on tap, re-check locally against the latest slots + remote broadcasts.
//   L3 sync       - BroadcastChannel (other tabs, instant) + polling (other devices).
//   L4 hold       - POST /api/holds reserves the time server-side while she fills the form.
import { api } from "../api.js";
import { config } from "../config.js";
import { t } from "../copy.js";
import { dateStrip, dateStripSkeleton } from "../components/dateStrip.js";
import { holdTimer } from "../components/holdTimer.js";
import { icon } from "../components/icons.js";
import { media } from "../components/media.js";
import { slotGrid, slotGridSkeleton } from "../components/slotGrid.js";
import { showToast } from "../components/toast.js";
import { navigate, parseHash, setTitle } from "../router.js";
import { activeHold, cacheAvailability, getState, loadCatalog, setState } from "../store.js";
import * as sync from "../sync.js";
import { announce, h } from "../utils/dom.js";
import { duration, money } from "../utils/format.js";
import { addDays, formatDay, nearestAvailable, overlaps, toLabel, todayISO, weekdayLong } from "../utils/time.js";
import { emptyState, errorState, pageHead } from "./shared.js";

const STRIP_DAYS = 14;
let ctx = null;

export async function render(root, params, query) {
  const c = (ctx = {
    alive: true,
    slug: params.slug,
    service: null,
    stripStart: todayISO(),
    days: [],
    date: query.date || null,
    pickOnLoad: query.pick ? Number(query.pick) : null,
    slots: [],
    justTaken: new Set(),
    remoteBusy: [], // [{date, start, end}] from other tabs since the last fetch
    picking: false,
    timers: [],
    stopPolling: null,
    unsubscribe: null,
    hosts: {},
    grid: null,
  });
  setTitle(t("timetable.title"));

  let catalog;
  try {
    catalog = await loadCatalog();
  } catch {
    root.append(h("div", { class: "container" }, pageHead({ title: t("timetable.title") }), errorState(t("timetable.error"), () => navigate(`/book/${params.slug}`))));
    return;
  }
  if (!c.alive) return;
  c.service = catalog.services.find((s) => s.slug === params.slug);
  if (!c.service) {
    root.append(
      h(
        "div",
        { class: "container stack" },
        pageHead({ title: t("services.notFound") }),
        h("a", { class: "btn btn--primary", href: "#/services", style: { "align-self": "flex-start" }, text: t("services.title") })
      )
    );
    return;
  }

  // A hold for a different service is released; one for this service is resumed.
  const hold = activeHold();
  if (hold && hold.service !== c.slug) await releaseHold();
  else if (hold && !c.date) c.date = hold.date;
  if (query.from && query.from > c.stripStart) c.stripStart = query.from;
  if (c.date && c.date > addDays(c.stripStart, STRIP_DAYS - 1)) c.stripStart = c.date;

  buildLayout(root);
  c.unsubscribe = sync.onMessage(onRemote);
  c.stopPolling = sync.startPolling(() => loadSlots({ silent: true }), config.pollSeconds);
  await loadSummary();
}

// ------------------------------------------------------------------ layout

function buildLayout(root) {
  const c = ctx;
  const s = c.service;
  const recommended = getState().recommendedSlug === s.slug;
  c.hosts.strip = h("div", {}, dateStripSkeleton());
  c.hosts.grid = h("div", { "aria-busy": "true" }, slotGridSkeleton());
  c.hosts.aside = h("div", { class: "summary" });
  c.hosts.bar = h("div", { class: "sticky-bar__inner" });

  const back = h("button", { class: "btn btn--ghost", type: "button", onclick: goBack }, icon("arrow-left", 18), t("cta.back"));
  root.append(
    h(
      "div",
      { class: "container" },
      h("div", { class: "back-row" }, back, h("span", { class: "step-label", text: t("timetable.step") })),
      pageHead({
        title: t("timetable.title"),
        sub: h(
          "p",
          { class: "service-line" },
          s.image ? h("span", { class: "service-line__thumb" }, media({ src: s.image, alt: "", ratio: "1x1" })) : null,
          recommended ? h("span", { class: "badge badge--pending", text: t("timetable.recommended") }) : null,
          `${s.name} · ${duration(s.duration_min)} · ${money(s.price_ghs)}`,
          h("a", { class: "btn btn--ghost btn--sm", href: "#/services", text: t("cta.change") })
        ),
      }),
      h(
        "div",
        { class: "split" },
        h(
          "div",
          { class: "stack stack--lg" },
          c.hosts.strip,
          c.hosts.grid,
          h(
            "p",
            { class: "legend", "aria-hidden": "true" },
            legend("", t("timetable.legend.available")),
            legend("taken", t("timetable.legend.booked")),
            legend("mine", t("timetable.legend.yours"))
          )
        ),
        h("aside", { class: "split__aside split__aside--lg-only", "aria-label": t("cta.continue") }, c.hosts.aside)
      )
    ),
    h("div", { class: "sticky-bar sticky-bar--lg-hidden" }, c.hosts.bar)
  );
  root.classList.add("page--with-bar", "page--bar-lg-hidden");
  document.body.classList.add("has-sticky-bar", "sticky-bar-lg-hidden");
  renderSelection();
}

function legend(kind, label) {
  return h("span", { class: "legend__item" }, h("span", { class: `legend__swatch${kind ? ` legend__swatch--${kind}` : ""}` }), label);
}

// ------------------------------------------------------------------ data

async function loadSummary() {
  const c = ctx;
  try {
    const { days } = await api.summary(c.slug, c.stripStart, STRIP_DAYS);
    if (!alive(c)) return;
    c.days = days;
    const inStrip = c.date && days.some((d) => d.date === c.date);
    if (!inStrip) {
      const firstOpen = days.find((d) => !d.closed && !d.beyond_horizon && d.open_count > 0);
      const firstNotClosed = days.find((d) => !d.closed && !d.beyond_horizon);
      c.date = (firstOpen || firstNotClosed || days[0]).date;
    }
    renderStrip();
    await loadSlots();
  } catch (err) {
    if (!alive(c)) return;
    c.hosts.strip.replaceChildren();
    c.hosts.grid.replaceChildren(errorState(t("timetable.error"), loadSummary, { whatsappText: t("wa.conflict", { service: c.service.name }) }));
  }
}

async function loadSlots({ silent = false } = {}) {
  const c = ctx;
  if (!c || !c.date) return;
  const date = c.date;
  if (!silent) {
    c.hosts.grid.setAttribute("aria-busy", "true");
    c.hosts.grid.replaceChildren(slotGridSkeleton());
  }
  const hold = activeHold();
  try {
    const data = await api.availability(c.slug, date, hold && hold.date === date ? hold.token : undefined);
    if (!alive(c) || c.date !== date) return;
    cacheAvailability(date, c.slug, data);
    const previous = new Map(c.slots.map((s) => [s.start_min, s.status]));
    if (silent) {
      // Animate anything that turned taken since we last looked (other devices, via polling).
      for (const s of data.slots) if (previous.get(s.start_min) === "available" && s.status === "taken") c.justTaken.add(s.start_min);
    }
    c.slots = data.slots;
    c.remoteBusy = c.remoteBusy.filter((b) => b.date !== date);
    c.closed = data.closed;
    renderGrid();
    if (c.pickOnLoad !== null) {
      const target = c.slots.find((s) => s.start_min === c.pickOnLoad);
      c.pickOnLoad = null;
      if (target && target.status === "available") pick(target);
    }
  } catch (err) {
    if (!alive(c) || silent) return;
    c.hosts.grid.replaceChildren(errorState(t("timetable.error"), () => loadSlots(), { whatsappText: t("wa.conflict", { service: c.service.name }) }));
  }
  c.hosts.grid.removeAttribute("aria-busy");
}

const alive = (c) => c && c.alive && ctx === c;

// ------------------------------------------------------------------ rendering

function renderStrip() {
  const c = ctx;
  c.hosts.strip.replaceChildren(
    dateStrip(c.days, {
      selected: c.date,
      canGoBack: c.stripStart > todayISO(),
      onSelect: selectDate,
      onShift: (dir) => {
        const next = addDays(c.stripStart, dir * 7);
        c.stripStart = next < todayISO() ? todayISO() : next;
        c.date = null;
        loadSummary();
      },
    })
  );
}

function myStart() {
  const hold = activeHold();
  return hold && hold.service === ctx.slug && hold.date === ctx.date ? hold.start_min : null;
}

function renderGrid() {
  const c = ctx;
  const focusedStart = document.activeElement && document.activeElement.dataset ? document.activeElement.dataset.start : undefined;
  if (c.closed) {
    const next = c.days.find((d) => d.date > c.date && !d.closed && !d.beyond_horizon);
    c.hosts.grid.replaceChildren(
      emptyState(
        t("day.closed", { weekday: weekdayLong(c.date) }),
        next ? h("button", { class: "btn btn--primary btn--sm", type: "button", text: t("day.nextOpen", { day: formatDay(next.date) }), onclick: () => selectDate(next.date) }) : null
      )
    );
    return;
  }
  const selected = myStart();
  const anyOpen = c.slots.some((s) => s.status === "available") || selected !== null;
  const parts = [];
  if (!anyOpen) {
    const next = c.days.find((d) => d.date > c.date && d.open_count > 0);
    parts.push(
      emptyState(
        next
          ? t("day.full", { day: weekdayLong(c.date), nextDay: weekdayLong(next.date), n: next.open_count })
          : t("day.fullNoNext", { day: weekdayLong(c.date) }),
        next ? h("button", { class: "btn btn--primary btn--sm", type: "button", text: t("day.nextOpen", { day: formatDay(next.date) }), onclick: () => selectDate(next.date) }) : null
      )
    );
  }
  c.grid = slotGrid(c.slots, { selectedStart: selected, justTaken: c.justTaken, onPick: pick });
  parts.push(c.grid);
  c.hosts.grid.replaceChildren(...parts);
  c.justTaken = new Set();
  if (focusedStart !== undefined) {
    const again = c.hosts.grid.querySelector(`button[data-start="${focusedStart}"]`);
    if (again && !again.disabled) again.focus({ preventScroll: true });
  }
  renderSelection();
}

/** Sticky bar (sm/md) and summary card (lg) share the same content. */
function renderSelection() {
  const c = ctx;
  for (const timer of c.timers) timer.stop();
  c.timers = [];
  const hold = activeHold();
  const s = c.service;
  const hasHold = hold && hold.service === c.slug;
  const range = hasHold ? `${toLabel(hold.start_min)}–${toLabel(hold.start_min + s.duration_min)}` : "";
  const when = hasHold ? `${formatDay(hold.date)} · ${range}` : t("timetable.pick");

  const timerEl = () => {
    if (!hasHold) return null;
    const timer = holdTimer({ expiresAtMs: hold.expiresAtMs, onExpire: onHoldExpired });
    c.timers.push(timer);
    return timer.el;
  };
  const extend = () =>
    hasHold && !hold.extended
      ? h("button", { class: "btn btn--ghost btn--sm", type: "button", hidden: true, dataset: { extend: "" }, text: t("hold.extend"), onclick: extendHold })
      : null;
  const continueBtn = () =>
    h("button", {
      class: "btn btn--primary",
      type: "button",
      disabled: !hasHold || c.picking,
      "aria-busy": c.picking ? "true" : null,
      text: t("cta.continue"),
      onclick: () => navigate("/book/details"),
    });

  c.hosts.bar.replaceChildren(
    ...[h("div", { class: "sticky-bar__summary" }, h("span", { class: "tabular", text: when }), timerEl()), extend(), continueBtn()].filter(Boolean)
  );
  const deposit = s.price_ghs ? money((Number(s.price_ghs) * 0.5).toFixed(2)) : t("deposit.askMina");
  const asideParts = [
    h(
      "div",
      { class: "summary__head" },
      h("div", { class: "summary__thumb" }, media({ src: s.image, alt: "", ratio: "1x1" })),
      h("div", {}, h("h2", { class: "service-card__title", text: s.name }), h("p", { class: "text-muted text-small", text: duration(s.duration_min) }))
    ),
    h("div", { class: "summary__row" }, h("span", { text: t("timetable.when") }), h("strong", { text: when })),
    h("div", { class: "summary__row" }, h("span", { text: t("services.price") }), h("strong", { text: money(s.price_ghs) })),
    h("div", { class: "summary__row" }, h("span", { text: t("deposit.label") }), h("strong", { text: deposit })),
    hasHold ? h("div", { class: "cluster" }, timerEl(), extend()) : null,
    continueBtn(),
  ];
  // replaceChildren() would print null as text, so drop empty parts first.
  c.hosts.aside.replaceChildren(...asideParts.filter(Boolean));
  // "Need more time?" appears in the last minute (WCAG 2.2.1).
  if (hasHold && !hold.extended) {
    const showAt = hold.expiresAtMs - 60000 - Date.now();
    const reveal = () => document.querySelectorAll("[data-extend]").forEach((b) => (b.hidden = false));
    if (showAt <= 0) reveal();
    else c.timers.push({ stop: ((id) => () => window.clearTimeout(id))(window.setTimeout(reveal, showAt)) });
  }
}

// ------------------------------------------------------------------ actions

async function selectDate(date) {
  const c = ctx;
  if (date === c.date) return;
  if (activeHold()) await releaseHold(); // IMPLEMENTATION §9.4 step 4
  c.date = date;
  c.slots = [];
  window.history.replaceState(null, "", `#/book/${c.slug}?date=${date}`);
  renderStrip();
  await loadSlots();
}

async function pick(slot) {
  const c = ctx;
  if (c.picking || slot.start_min === myStart()) return;

  // L2: re-check against the latest knowledge before asking the server.
  const latest = c.slots.find((s) => s.start_min === slot.start_min);
  const remoteClash = c.remoteBusy.some((b) => b.date === c.date && overlaps(slot.start_min, slot.end_min, b.start, b.end));
  if (!latest || latest.status !== "available" || remoteClash) {
    if (latest) latest.status = "taken";
    c.justTaken.add(slot.start_min);
    renderGrid();
    conflictToast(slot, nearestAvailable(c.slots, slot.start_min).map((s) => ({ date: c.date, start_min: s.start_min, label: s.label })));
    return;
  }

  c.picking = true;
  c.grid && c.grid.setGhost(slot.start_min);
  renderSelection();
  if (activeHold()) await releaseHold({ rerender: false });
  try {
    const res = await api.createHold(c.slug, c.date, slot.start_min);
    if (!alive(c)) {
      api.releaseHold(res.token).catch(() => {});
      return;
    }
    setState({
      hold: {
        token: res.token,
        service: c.slug,
        date: res.date,
        start_min: res.start_min,
        end_min: res.end_min,
        label: res.label,
        expiresAtMs: Date.now() + res.ttl_seconds * 1000,
        extended: false,
      },
    });
    sync.broadcast("slot-taken", { date: res.date, start_min: res.start_min, end_min: res.end_min, service: c.slug });
    announce(`${res.label}, ${t("timetable.legend.yours")}`);
  } catch (err) {
    if (!alive(c)) return;
    if (err.code === "SLOT_TAKEN") {
      conflictToast(slot, err.alternatives || []);
      c.picking = false;
      await loadSlots({ silent: true });
      const s = c.slots.find((x) => x.start_min === slot.start_min);
      if (s && s.status === "taken") {
        c.justTaken.add(s.start_min);
        renderGrid();
      }
      return;
    }
    showToast(err.code === "NETWORK" ? t("error.network") : err.message || t("error.generic"));
  } finally {
    c.picking = false;
  }
  if (alive(c)) renderGrid();
}

function conflictToast(slot, alternatives) {
  const actions = alternatives.slice(0, 3).map((alt) => ({
    label: alt.date && alt.date !== ctx.date ? `${formatDay(alt.date)} ${alt.label}` : alt.label,
    onClick: () => goToAlternative(alt),
  }));
  showToast(actions.length ? t("conflict.toast", { time: slot.label }) : t("conflict.none"), { actions });
}

function goToAlternative(alt) {
  const c = ctx;
  if (!c) return;
  if (!alt.date || alt.date === c.date) {
    const target = c.slots.find((s) => s.start_min === alt.start_min);
    if (target) pick(target);
    return;
  }
  c.pickOnLoad = alt.start_min;
  if (!c.days.some((d) => d.date === alt.date)) {
    c.stripStart = alt.date;
    c.date = alt.date;
    loadSummary();
  } else {
    selectDate(alt.date);
  }
}

async function releaseHold({ rerender = true } = {}) {
  const hold = getState().hold;
  if (!hold) return;
  setState({ hold: null });
  sync.broadcast("slot-released", { date: hold.date, start_min: hold.start_min, end_min: hold.end_min });
  try {
    await api.releaseHold(hold.token);
  } catch {
    /* already gone (expired/purged): nothing to do */
  }
  if (rerender && ctx && ctx.alive && ctx.hosts.grid) renderSelection();
}

async function extendHold() {
  // No extend endpoint: release and re-hold the same start (gets a fresh TTL). Offered once.
  const c = ctx;
  const hold = activeHold();
  if (!hold || hold.extended) return;
  const slotLike = { start_min: hold.start_min, label: hold.label };
  setState({ hold: null });
  try {
    await api.releaseHold(hold.token);
  } catch {
    /* ignore */
  }
  try {
    const res = await api.createHold(c.slug, hold.date, hold.start_min);
    setState({ hold: { ...hold, token: res.token, expiresAtMs: Date.now() + res.ttl_seconds * 1000, extended: true } });
    showToast(t("hold.extended"));
  } catch (err) {
    showToast(t("hold.lost"));
    if (err.code === "SLOT_TAKEN") conflictToast(slotLike, err.alternatives || []);
  }
  if (alive(c)) {
    await loadSlots({ silent: true });
    renderGrid();
  }
}

function onHoldExpired() {
  const hold = getState().hold;
  if (!hold) return;
  setState({ hold: null });
  const message = t("hold.expired", { time: hold.label });
  showToast(message);
  announce(message, "assertive");
  sync.broadcast("slot-released", { date: hold.date, start_min: hold.start_min, end_min: hold.end_min });
  if (ctx && ctx.alive) loadSlots({ silent: true }); // "Slot rechecked automatically"
}

// ------------------------------------------------------------------ sync (L3)

function onRemote(msg) {
  const c = ctx;
  if (!c || !c.alive || !c.date) return;
  if (msg.type === "slot-released") {
    if (msg.date === c.date) loadSlots({ silent: true });
    return;
  }
  if (msg.type !== "slot-taken" && msg.type !== "slot-booked") return;
  if (msg.date !== c.date) return;
  c.remoteBusy.push({ date: msg.date, start: msg.start_min, end: msg.end_min });
  const mine = myStart();
  let changed = false;
  for (const s of c.slots) {
    if (s.status === "available" && s.start_min !== mine && overlaps(s.start_min, s.end_min, msg.start_min, msg.end_min)) {
      s.status = "taken";
      c.justTaken.add(s.start_min); // shake, then Booked style (DESIGN §9)
      changed = true;
    }
  }
  if (changed) renderGrid();
}

function goBack() {
  releaseHold();
  if (window.history.length > 1) window.history.back();
  else navigate("/services");
}

export function destroy() {
  const c = ctx;
  if (!c) return;
  c.alive = false;
  if (c.stopPolling) c.stopPolling();
  if (c.unsubscribe) c.unsubscribe();
  for (const timer of c.timers) timer.stop();
  ctx = null;
  document.body.classList.remove("has-sticky-bar", "sticky-bar-lg-hidden");
  const main = document.getElementById("main");
  if (main) main.classList.remove("page--with-bar", "page--bar-lg-hidden");
  // Leaving the booking flow (anywhere except the details step) frees the time for others.
  if (parseHash().path !== "/book/details" && activeHold()) releaseHold({ rerender: false });
}
