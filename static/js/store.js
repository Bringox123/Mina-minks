// Single state object + tiny pub/sub (IMPLEMENTATION §9.2, ARCH §5.4).
// Only draftDetails and lastBooking are persisted. Availability is never trusted for writes.
import { api } from "./api.js";

const LS_DRAFT = "mm.draft";
const LS_LAST = "mm.lastBooking";
const LS_CARE = "mm.aftercareTicks";

function load(key, fallback) {
  try {
    const raw = window.localStorage.getItem(key);
    return raw ? JSON.parse(raw) : fallback;
  } catch {
    return fallback;
  }
}

function save(key, value) {
  try {
    if (value === null || value === undefined) window.localStorage.removeItem(key);
    else window.localStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* private mode / quota: persistence is a nicety only */
  }
}

const state = {
  catalog: null, // {services, policies, aftercare, aftercare_kit, deposit_rate, hours}
  compare: [], // up to 3 slugs
  recommendedSlug: null,
  availability: {}, // "date|slug" -> {fetchedAt, data}
  hold: null, // {token, service, date, start_min, end_min, label, expiresAtMs, extended}
  draftDetails: load(LS_DRAFT, { name: "", phone: "", email: "", notes: "" }),
  lastBooking: load(LS_LAST, null), // {reference, key, phone}
  chat: { messages: [], pending: false, mode: "ai", lastResponse: null, open: false, error: null },
  online: navigator.onLine,
};

const listeners = new Set();

export function getState() {
  return state;
}

export function setState(patch) {
  Object.assign(state, patch);
  if ("draftDetails" in patch) save(LS_DRAFT, state.draftDetails);
  if ("lastBooking" in patch) save(LS_LAST, state.lastBooking);
  for (const fn of [...listeners]) fn(state, patch);
}

export function subscribe(fn) {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

let catalogPromise = null;
/** Menu, policies, hours: fetched once and cached. */
export function loadCatalog() {
  if (state.catalog) return Promise.resolve(state.catalog);
  if (!catalogPromise) {
    catalogPromise = api
      .services()
      .then((data) => {
        setState({ catalog: data });
        return data;
      })
      .finally(() => {
        catalogPromise = null;
      });
  }
  return catalogPromise;
}

export function serviceBySlug(slug) {
  return state.catalog ? state.catalog.services.find((s) => s.slug === slug) || null : null;
}

export function toggleCompare(slug) {
  const has = state.compare.includes(slug);
  if (!has && state.compare.length >= 3) return false;
  setState({ compare: has ? state.compare.filter((s) => s !== slug) : [...state.compare, slug] });
  return true;
}

export function cacheAvailability(date, slug, data) {
  setState({ availability: { ...state.availability, [`${date}|${slug}`]: { fetchedAt: Date.now(), data } } });
}

export function getCachedAvailability(date, slug) {
  return state.availability[`${date}|${slug}`] || null;
}

export function aftercareTicks(ref) {
  return load(LS_CARE, {})[ref] || [];
}

export function setAftercareTicks(ref, keys) {
  const all = load(LS_CARE, {});
  all[ref] = keys;
  save(LS_CARE, all);
}

/** Hold is valid only while its countdown runs. The server is the truth; this just avoids stale UI. */
export function activeHold() {
  const hold = state.hold;
  if (!hold) return null;
  if (hold.expiresAtMs <= Date.now()) return null;
  return hold;
}
