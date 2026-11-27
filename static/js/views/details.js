// Details #/book/details (DESIGN §11.7). Guard: requires an active hold.
import { api } from "../api.js";
import { t } from "../copy.js";
import { holdTimer } from "../components/holdTimer.js";
import { icon } from "../components/icons.js";
import { media } from "../components/media.js";
import { actionChips } from "../components/chips.js";
import { openSheet } from "../components/sheet.js";
import { showToast } from "../components/toast.js";
import { navigate, setTitle } from "../router.js";
import { activeHold, getState, loadCatalog, setState, subscribe } from "../store.js";
import * as sync from "../sync.js";
import { h } from "../utils/dom.js";
import { duration, looksLikeGhanaPhone, money } from "../utils/format.js";
import { formatDay, toLabel } from "../utils/time.js";
import { loadingScreen, pageHead } from "./shared.js";

let ctx = null;

export async function render(root) {
  setTitle(t("details.title"));
  const hold = activeHold();
  if (!hold) {
    const last = getState().hold;
    showToast(t("details.noHold"));
    navigate(last ? `/book/${last.service}` : "/services", { replace: true });
    return;
  }
  const c = (ctx = { alive: true, timers: [], submitting: false, unsubscribe: null, fields: {} });
  let catalog;
  try {
    catalog = await loadCatalog();
  } catch {
    catalog = { services: [], policies: [] };
  }
  if (!c.alive) return;
  const service = catalog.services.find((s) => s.slug === hold.service) || { name: hold.service, duration_min: hold.end_min - hold.start_min, price_ghs: null };
  const draft = getState().draftDetails;

  const field = (name, { label, type = "text", optional = false, help = "", prefix = "", attrs = {}, multiline = false }) => {
    const id = `f-${name}`;
    const helpId = `${id}-help`;
    const errorId = `${id}-error`;
    const input = h(multiline ? "textarea" : "input", {
      class: "field__input",
      id,
      name,
      type: multiline ? null : type,
      value: multiline ? null : draft[name] || "",
      "aria-describedby": help ? helpId : null,
      ...attrs,
    });
    if (multiline) input.value = draft[name] || "";
    const error = h("p", { class: "field__error", id: errorId, hidden: true });
    input.addEventListener("input", () => {
      setState({ draftDetails: { ...getState().draftDetails, [name]: input.value } });
      if (input.getAttribute("aria-invalid") === "true") validateField(name);
    });
    input.addEventListener("blur", () => validateField(name)); // validate on blur, not every keystroke
    c.fields[name] = { input, error, errorId, helpId: help ? helpId : null };
    return h(
      "div",
      { class: "field" },
      h("label", { class: "field__label", for: id }, label, optional ? h("span", { class: "field__optional", text: ` ${t("details.optional")}` }) : null),
      prefix ? h("div", { class: "field__group" }, h("span", { class: "field__prefix", "aria-hidden": "true", text: prefix }), input) : input,
      help ? h("p", { class: "field__help", id: helpId, text: help }) : null,
      error
    );
  };

  const policyBox = h("input", { type: "checkbox", id: "f-policy", name: "policy" });
  const policyError = h("p", { class: "field__error", id: "f-policy-error", hidden: true });
  c.fields.policy = { input: policyBox, error: policyError, errorId: "f-policy-error" };
  policyBox.addEventListener("change", () => validateField("policy"));

  const deposit = service.price_ghs ? money((Number(service.price_ghs) * 0.5).toFixed(2)) : t("deposit.askMina");
  const confirmBtn = h("button", { class: "btn btn--primary", type: "submit", form: "details-form", text: t("cta.confirm") });
  c.confirmBtn = confirmBtn;
  const timer = holdTimer({ expiresAtMs: hold.expiresAtMs, onExpire: onExpired });
  c.timers.push(timer);

  const form = h(
    "form",
    { class: "stack stack--lg", id: "details-form", novalidate: true },
    field("name", { label: t("details.name"), attrs: { autocomplete: "name", required: true, maxlength: "60" } }),
    field("phone", {
      label: t("details.phone"),
      type: "tel",
      prefix: "+233",
      help: t("details.phoneHelp"),
      attrs: { autocomplete: "tel", inputmode: "tel", required: true, maxlength: "20" },
    }),
    field("email", { label: t("details.email"), type: "email", optional: true, attrs: { autocomplete: "email", maxlength: "254" } }),
    field("notes", { label: t("details.notes"), optional: true, help: t("details.notesHelp"), multiline: true, attrs: { maxlength: "500", rows: "3" } }),
    h(
      "details",
      { class: "policy", open: true },
      h("summary", { class: "policy__summary", text: t("details.policies") }),
      h("ul", { class: "policy__list" }, (catalog.policies || []).map((p) => h("li", {}, h("strong", { text: p.title }), p.text)))
    ),
    h("div", { class: "field" }, h("label", { class: "checkbox", for: "f-policy" }, policyBox, h("span", { text: t("details.agree") })), policyError),
    h(
      "div",
      { class: "deposit-row" },
      h("div", { class: "stack stack--sm" }, h("strong", { text: t("deposit.label") }), h("span", { class: "deposit-row__note", text: t("deposit.simulated") })),
      h("span", { class: "price", text: deposit })
    ),
    h("p", { class: "text-muted text-small", text: t("details.privacy") })
  );
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    submit();
  });

  const when = `${formatDay(hold.date)} · ${toLabel(hold.start_min)}–${toLabel(hold.start_min + service.duration_min)}`;
  root.append(
    h(
      "div",
      { class: "container" },
      h(
        "div",
        { class: "back-row" },
        h("button", { class: "btn btn--ghost", type: "button", onclick: () => navigate(`/book/${hold.service}?date=${hold.date}`) }, icon("arrow-left", 18), t("cta.back")),
        h("span", { class: "step-label", text: t("details.step") })
      ),
      pageHead({
        title: t("details.title"),
        sub: h(
          "p",
          { class: "service-line" },
          service.image ? h("span", { class: "service-line__thumb" }, media({ src: service.image, alt: "", ratio: "1x1" })) : null,
          `${service.name} · ${duration(service.duration_min)} · `,
          h("span", { class: "tabular", text: when })
        ),
      }),
      h("div", { style: { "max-width": "560px" } }, form)
    ),
    h(
      "div",
      { class: "sticky-bar" },
      h("div", { class: "sticky-bar__inner" }, h("div", { class: "sticky-bar__summary" }, h("span", { class: "tabular", text: when }), timer.el), confirmBtn)
    )
  );
  root.classList.add("page--with-bar");
  document.body.classList.add("has-sticky-bar");
  c.unsubscribe = subscribe((state, patch) => {
    if ("online" in patch) updateOnline();
  });
  updateOnline();
}

function updateOnline() {
  if (!ctx) return;
  ctx.confirmBtn.disabled = !getState().online || ctx.submitting; // DESIGN §15: no confirm while offline
}

function setError(name, message) {
  const f = ctx.fields[name];
  if (!f) return;
  f.error.replaceChildren(...(message ? [icon("alert", 16), message] : []));
  f.error.hidden = !message;
  f.input.setAttribute("aria-invalid", message ? "true" : "false");
  const describedBy = [f.helpId, message ? f.errorId : null].filter(Boolean).join(" ");
  if (describedBy) f.input.setAttribute("aria-describedby", describedBy);
  else f.input.removeAttribute("aria-describedby");
}

function validateField(name) {
  const f = ctx && ctx.fields[name];
  if (!f) return true;
  const value = f.input.type === "checkbox" ? f.input.checked : f.input.value.trim();
  let message = "";
  if (name === "name" && (value.length < 2 || value.length > 60)) message = t("form.name.error");
  if (name === "phone" && !looksLikeGhanaPhone(value)) message = t("form.phone.error");
  if (name === "email" && value && !/^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(value)) message = t("form.email.error");
  if (name === "policy" && !value) message = t("form.policy.error");
  setError(name, message);
  return !message;
}

async function submit() {
  const c = ctx;
  if (!c || c.submitting) return; // double-submit guard (plus server idempotency)
  const order = ["name", "phone", "email", "policy"];
  const valid = order.map(validateField);
  const firstBad = order.find((_, i) => !valid[i]);
  if (firstBad) {
    c.fields[firstBad].input.focus();
    return;
  }
  const hold = activeHold();
  if (!hold) return onExpired();

  c.submitting = true;
  updateOnline();
  c.confirmBtn.setAttribute("aria-busy", "true");
  const overlay = loadingScreen(t("confirming"));
  document.body.append(overlay);
  const d = getState().draftDetails;
  try {
    const { booking } = await api.confirm(
      hold.token,
      { name: d.name.trim(), phone: d.phone.trim(), email: (d.email || "").trim(), notes: (d.notes || "").trim() },
      c.fields.policy.input.checked
    );
    sync.broadcast("slot-booked", { date: hold.date, start_min: hold.start_min, end_min: hold.end_min, service: hold.service });
    setState({
      hold: null,
      lastBooking: { reference: booking.reference, key: booking.key, phone: d.phone.trim() },
      draftDetails: { ...d, notes: "" },
    });
    navigate(`/booking/${booking.reference}?key=${encodeURIComponent(booking.key)}&new=1`, { replace: true });
  } catch (err) {
    if (!alive(c)) return;
    if (err.code === "VALIDATION_ERROR" && err.fields) {
      const map = { name: "name", phone: "phone", email: "email", notes: "notes", policy_accepted: "policy" };
      for (const [key, message] of Object.entries(err.fields)) setError(map[key] || key, message);
      const first = Object.keys(err.fields).map((k) => map[k] || k).find((k) => c.fields[k]);
      if (first) c.fields[first].input.focus();
    } else if (err.code === "SLOT_TAKEN") {
      setState({ hold: null });
      conflictSheet(hold, err.alternatives || []);
    } else if (err.code === "HOLD_EXPIRED") {
      onExpired();
    } else {
      showToast(err.code === "NETWORK" ? t("error.network") : t("error.generic"));
    }
  } finally {
    overlay.remove();
    if (alive(c)) {
      c.submitting = false;
      c.confirmBtn.removeAttribute("aria-busy");
      updateOnline();
    }
  }
}

function conflictSheet(hold, alternatives) {
  let close = () => {};
  const content = h(
    "div",
    { class: "stack" },
    h("p", { text: alternatives.length ? t("conflict.sheet.sub") : t("conflict.none") }),
    alternatives.length
      ? actionChips(
          alternatives.map((a) => ({ ...a, label: a.date !== hold.date ? `${formatDay(a.date)} ${a.label}` : a.label })),
          (alt) => {
            close();
            navigate(`/book/${hold.service}?date=${alt.date}&pick=${alt.start_min}`);
          },
          { className: "cluster" }
        )
      : null,
    h("button", {
      class: "btn btn--primary",
      type: "button",
      text: t("cta.pickAnother"),
      onclick: () => {
        close();
        navigate(`/book/${hold.service}?date=${hold.date}`);
      },
    })
  );
  close = openSheet({ title: t("conflict.sheet.title"), content });
}

function onExpired() {
  const hold = getState().hold;
  setState({ hold: null });
  if (hold) {
    showToast(t("hold.expired", { time: hold.label }));
    sync.broadcast("slot-released", { date: hold.date, start_min: hold.start_min, end_min: hold.end_min });
    navigate(`/book/${hold.service}?date=${hold.date}`);
  } else {
    navigate("/services");
  }
}

const alive = (c) => c && c.alive && ctx === c;

export function destroy() {
  if (!ctx) return;
  ctx.alive = false;
  for (const timer of ctx.timers) timer.stop();
  if (ctx.unsubscribe) ctx.unsubscribe();
  ctx = null;
  document.body.classList.remove("has-sticky-bar");
  const main = document.getElementById("main");
  if (main) main.classList.remove("page--with-bar");
}
