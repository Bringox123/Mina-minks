// Live slot sync (IMPLEMENTATION §7.3, layer L3).
// - Same browser, other tabs: BroadcastChannel("minaminks-slots"), instant.
// - Other devices: polling, paused while the tab is hidden or offline.
// This is a UX layer only. The server's slot-block claim is the guarantee.
import { debugLog } from "./config.js";

const CHANNEL = "minaminks-slots";
const tabId = Math.random().toString(36).slice(2, 10);
const channel = "BroadcastChannel" in window ? new BroadcastChannel(CHANNEL) : null;
const handlers = new Set();

if (channel) {
  channel.addEventListener("message", (event) => {
    const msg = event.data;
    if (!msg || msg.sender === tabId) return;
    debugLog("sync ←", msg);
    for (const fn of [...handlers]) fn(msg);
  });
}

/**
 * type: "slot-taken" | "slot-booked" | "slot-released"
 * payload: {date, start_min, end_min, service}
 */
export function broadcast(type, payload) {
  if (!channel) return;
  const msg = { type, ...payload, sender: tabId, at: Date.now() };
  debugLog("sync →", msg);
  channel.postMessage(msg);
}

export function onMessage(fn) {
  handlers.add(fn);
  return () => handlers.delete(fn);
}

export const isSupported = () => Boolean(channel);

/** Run `fn` every `seconds` while visible and online. Returns stop(). */
export function startPolling(fn, seconds) {
  let timer = null;
  const tick = () => {
    if (document.visibilityState === "visible" && navigator.onLine) fn();
  };
  const start = () => {
    stop();
    timer = window.setInterval(tick, Math.max(2, seconds) * 1000);
  };
  const stop = () => {
    if (timer) window.clearInterval(timer);
    timer = null;
  };
  const onVisibility = () => {
    if (document.visibilityState === "visible") {
      tick(); // catch up immediately on return
      start();
    } else {
      stop();
    }
  };
  document.addEventListener("visibilitychange", onVisibility);
  window.addEventListener("online", tick);
  start();
  return () => {
    stop();
    document.removeEventListener("visibilitychange", onVisibility);
    window.removeEventListener("online", tick);
  };
}
