// Chat controller: owns the conversation in the store, talks to /api/assistant,
// and turns quick replies into navigation. Used by the floating panel and #/consult.
import { api } from "./api.js";
import { config } from "./config.js";
import { t } from "./copy.js";
import { navigate } from "./router.js";
import { getState, loadCatalog, setState } from "./store.js";
import { whatsappLink } from "./utils/format.js";

const HISTORY_LIMIT = 10;

function chat() {
  return getState().chat;
}

function patch(next) {
  setState({ chat: { ...chat(), ...next } });
}

export function ensureGreeting() {
  if (chat().messages.length) return;
  patch({
    messages: [
      {
        role: "assistant",
        content: t("chat.greeting"),
        response: { quick_replies: [t("chat.chip.first"), t("chat.chip.before"), t("chat.chip.refill")], progress: { step: 1, total: 4 } },
      },
    ],
  });
}

function history(messages) {
  return messages
    .filter((m) => m.role === "user" || m.role === "assistant")
    .slice(-HISTORY_LIMIT)
    .map((m) => ({ role: m.role, content: m.content }));
}

export async function send(text) {
  const messages = [...chat().messages.filter((m) => m.role !== "system"), { role: "user", content: text }];
  patch({ messages, pending: true });
  await ask(messages);
}

async function ask(messages) {
  try {
    const response = await api.assistant(history(messages));
    if (response.recommendation) setState({ recommendedSlug: response.recommendation.slug });
    patch({
      messages: [...messages, { role: "assistant", content: response.reply, response }],
      pending: false,
      mode: response.mode,
      lastResponse: response,
    });
  } catch (err) {
    const content = err.code === "RATE_LIMITED" ? t("chat.rateLimited") : t("chat.error");
    patch({ messages: [...messages, { role: "system", content }], pending: false });
  }
}

export function retry() {
  const messages = chat().messages.filter((m) => m.role !== "system");
  patch({ messages, pending: true });
  ask(messages);
}

function lastRecommendation() {
  const r = chat().lastResponse;
  return r && r.recommendation ? r.recommendation : null;
}

export function restart() {
  patch({ messages: [], pending: false, lastResponse: null });
  ensureGreeting();
}

/**
 * Quick replies are plain strings (API contract). A few are actions rather than answers;
 * everything else is sent back as her reply. Returns true if it navigated away.
 */
export async function handleChip(text) {
  const rec = lastRecommendation();
  if (text === t("chat.chip.whatsapp")) {
    window.open(whatsappLink(config.whatsapp, t("wa.medical")), "_blank", "noopener");
    return false;
  }
  if (text === t("chat.chip.timetable")) {
    navigate(rec ? `/book/${rec.slug}` : "/services");
    return true;
  }
  if (text === t("chat.chip.looks")) {
    const style = rec && rec.service ? styleFor(rec.service) : "";
    navigate(style ? `/looks?style=${style}` : "/looks");
    return true;
  }
  if (text === t("chat.chip.compare")) {
    if (rec && rec.alternative) setState({ compare: [rec.slug, rec.alternative] });
    navigate("/services?compare=1");
    return true;
  }
  if (text === t("chat.chip.consultation")) {
    navigate("/book/consultation");
    return true;
  }
  const prefix = t("chat.bookPrefix");
  if (text.startsWith(prefix)) {
    const catalog = await loadCatalog().catch(() => null);
    const name = text.slice(prefix.length).trim().toLowerCase();
    const service = catalog && catalog.services.find((s) => s.name.toLowerCase() === name);
    if (service) {
      navigate(`/book/${service.slug}`);
      return true;
    }
  }
  if (text === t("chat.chip.restart")) {
    restart();
    return false;
  }
  send(text);
  return false;
}

export function styleFor(service) {
  const map = { Classic: "classic", Hybrid: "hybrid", Textured: "wet", Volume: service.slug === "mega-volume" ? "mega" : "volume" };
  return map[service.category] || "";
}
