// Non-secret runtime config from <body data-*> (ARCHITECTURE §12). Never contains secrets.
const data = document.body ? document.body.dataset : {};
const params = new URLSearchParams(window.location.search);

const int = (value, fallback) => {
  const n = Number.parseInt(value, 10);
  return Number.isFinite(n) ? n : fallback;
};

export const config = Object.freeze({
  pollSeconds: int(data.pollSeconds, 8),
  holdTtl: int(data.holdTtl, 300),
  slotStep: int(data.slotStep, 15),
  buffer: int(data.buffer, 15),
  whatsapp: data.whatsapp || "",
  phone: data.phone || "",
  email: data.email || "",
  // `?as=A` labels the tab for the two-client demo (DESIGN §13.3).
  clientLabel: (params.get("as") || "").slice(0, 12),
  debug: params.get("debug") === "1",
});

if (config.debug) {
  // The single allowed global, for poking at state from the console.
  window.__MM_DEBUG = { config };
}

export function debugLog(...args) {
  if (config.debug) console.log("[minaminks]", ...args);
}
