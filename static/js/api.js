// All network goes through here: JSON, CSRF header, timeout, and ONE error shape
// ({code, message, status, ...}) for every failure, network included (ARCH §10.3).
import { debugLog } from "./config.js";
import { t } from "./copy.js";

const DEFAULT_TIMEOUT_MS = 12000;

export class ApiError extends Error {
  constructor({ code, message, status = 0, ...extra }) {
    super(message);
    this.code = code;
    this.status = status;
    Object.assign(this, extra); // alternatives, fields, ...
  }
}

function csrfToken() {
  const match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
  return match ? decodeURIComponent(match[1]) : "";
}

export async function request(method, path, body, { timeout = DEFAULT_TIMEOUT_MS, signal } = {}) {
  const controller = new AbortController();
  const timer = window.setTimeout(() => controller.abort(), timeout);
  if (signal) signal.addEventListener("abort", () => controller.abort(), { once: true });

  const headers = { Accept: "application/json" };
  if (body !== undefined) headers["Content-Type"] = "application/json";
  if (!["GET", "HEAD"].includes(method)) headers["X-CSRFToken"] = csrfToken();

  const started = performance.now();
  let response;
  try {
    response = await fetch(path, {
      method,
      headers,
      body: body === undefined ? undefined : JSON.stringify(body),
      credentials: "same-origin",
      signal: controller.signal,
    });
  } catch (err) {
    window.clearTimeout(timer);
    if (signal && signal.aborted) throw new ApiError({ code: "ABORTED", message: "aborted" });
    throw new ApiError({ code: "NETWORK", message: t("error.network") });
  }
  window.clearTimeout(timer);
  debugLog(`${method} ${path} → ${response.status} in ${Math.round(performance.now() - started)}ms`);

  if (response.status === 204) return null;
  let data = null;
  try {
    data = await response.json();
  } catch {
    data = null;
  }
  if (!response.ok) {
    const error = (data && data.error) || {};
    throw new ApiError({
      ...error,
      code: error.code || (response.status >= 500 ? "SERVER_ERROR" : "HTTP_ERROR"),
      message: error.message || t("error.generic"),
      status: response.status,
    });
  }
  return data;
}

export const get = (path, opts) => request("GET", path, undefined, opts);
export const post = (path, body, opts) => request("POST", path, body ?? {}, opts);
export const del = (path, opts) => request("DELETE", path, undefined, opts);

const qs = (params) => new URLSearchParams(Object.entries(params).filter(([, v]) => v !== undefined && v !== null && v !== "")).toString();

// Endpoint helpers (IMPLEMENTATION §8 is the source of truth for paths).
export const api = {
  services: () => get("/api/services"),
  service: (slug) => get(`/api/services/${encodeURIComponent(slug)}`),
  looks: (style) => get(`/api/looks?${qs({ category: style })}`),
  availability: (service, date, hold, opts) => get(`/api/availability?${qs({ service, date, hold })}`, opts),
  summary: (service, from, days = 14) => get(`/api/availability/summary?${qs({ service, from, days })}`),
  createHold: (service, date, startMin) => post("/api/holds", { service, date, start_min: startMin }),
  releaseHold: (token) => del(`/api/holds/${encodeURIComponent(token)}`),
  confirm: (token, client, policyAccepted) => post("/api/bookings", { token, client, policy_accepted: policyAccepted }),
  booking: (ref, { phone, key } = {}) => get(`/api/bookings/${encodeURIComponent(ref)}?${qs({ phone, key })}`),
  assistant: (messages) => post("/api/assistant", { messages }, { timeout: 20000 }),
};
