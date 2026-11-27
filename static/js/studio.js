// Mina's dashboard behaviour (DESIGN §14): drawer, status changes, reschedule, block time.
// Every write goes to /studio/api/*, which calls booking.services (same invariants as clients).
import { ApiError, del, get, post } from "./api.js";
import { t } from "./copy.js";
import { icon } from "./components/icons.js";
import { media } from "./components/media.js";
import { openSheet } from "./components/sheet.js";
import { slotGrid, slotGridSkeleton } from "./components/slotGrid.js";
import { showToast } from "./components/toast.js";
import { h } from "./utils/dom.js";
import { money, whatsappLink } from "./utils/format.js";
import { formatDay, formatLong, toLabel } from "./utils/time.js";

const data = JSON.parse(document.getElementById("studio-data").textContent);
const byRef = new Map(data.bookings.map((b) => [b.reference, b]));
const blockedById = new Map(data.blocked.map((b) => [b.id, b]));
const FLASH = "mm.studio.flash";

// ------------------------------------------------------------ flash toasts across reloads

function flash(message, extra = {}) {
  sessionStorage.setItem(FLASH, JSON.stringify({ message, at: Date.now(), ...extra }));
  window.location.reload();
}

function showFlash() {
  const raw = sessionStorage.getItem(FLASH);
  if (!raw) return;
  sessionStorage.removeItem(FLASH);
  const f = JSON.parse(raw);
  if (Date.now() - f.at > 15000) return;
  const actions = [];
  if (f.undo && Date.now() - f.at < 5000 + 2000) {
    actions.push({ label: t("studio.undo"), onClick: () => setStatus(f.undo.ref, f.undo.status, t("studio.restored")) });
  }
  if (f.aftercareUrl) {
    actions.push({
      label: t("studio.copyLink"),
      onClick: async () => {
        try {
          await navigator.clipboard.writeText(f.aftercareUrl);
          showToast(t("studio.linkCopied"));
        } catch {
          showToast(f.aftercareUrl, { timeout: 20000 }); // clipboard blocked: show the link to copy by hand
        }
      },
    });
  }
  if (f.whatsappUrl) actions.push({ label: t("studio.sendWhatsApp"), onClick: () => window.open(f.whatsappUrl, "_blank", "noopener") });
  showToast(f.aftercareUrl ? `${f.message} ${t("studio.aftercareReady")}` : f.message, { actions, keep: Boolean(f.aftercareUrl) });
}

function fail(err) {
  const msg = err instanceof ApiError ? err.message : t("error.generic");
  showToast(msg);
}

// ------------------------------------------------------------ actions

async function setStatus(ref, status, message, extra = {}) {
  try {
    const res = await post(`/studio/api/bookings/${encodeURIComponent(ref)}/status`, { status });
    const payload = { ...extra };
    if (status === "completed") {
      payload.undo = { ref, status: res.previous_status };
      payload.aftercareUrl = res.aftercare_url;
      payload.whatsappUrl = res.whatsapp_url;
    }
    flash(message, payload);
  } catch (err) {
    fail(err);
  }
}

function confirmDialog(text, yesLabel, onYes) {
  let close = () => {};
  const content = h(
    "div",
    { class: "stack" },
    h("p", { text }),
    h(
      "div",
      { class: "cluster" },
      h("button", { class: "btn btn--danger", type: "button", text: yesLabel, onclick: () => { close(); onYes(); } }),
      h("button", { class: "btn btn--secondary", type: "button", text: t("studio.keep"), onclick: () => close() })
    )
  );
  close = openSheet({ title: yesLabel, content });
}

function openBooking(b) {
  let close = () => {};
  const fact = (label, value) => [h("dt", { text: label }), h("dd", {}, value)];
  const active = b.status === "confirmed" || b.status === "pending";
  const phone = b.client_phone;
  const reschedule = h("div", { class: "reschedule", hidden: true });

  const content = h(
    "div",
    { class: "stack stack--lg" },
    b.service && b.service.image
      ? h(
          "div",
          { class: "summary__head" },
          h("div", { class: "summary__thumb" }, media({ src: b.service.image, alt: "", ratio: "1x1" })),
          h(
            "div",
            {},
            h("p", { class: "eyebrow", text: b.service.category || t("studio.service") }),
            h("p", { class: "service-card__title", text: b.service.name })
          )
        )
      : null,
    h(
      "dl",
      { class: "drawer-facts" },
      fact(t("studio.client"), b.client_name),
      fact(
        t("studio.phone"),
        h(
          "span",
          { class: "cluster", style: { "--cluster-gap": "8px" } },
          h("a", { class: "link", href: `tel:${phone}`, text: phone }),
          h("a", { class: "link", href: whatsappLink(phone), target: "_blank", rel: "noopener" }, icon("whatsapp", 16), t("cta.whatsapp"))
        )
      ),
      b.client_email ? fact(t("studio.email"), h("a", { class: "link", href: `mailto:${b.client_email}`, text: b.client_email })) : null,
      fact(t("studio.service"), b.service.name),
      fact(t("studio.when"), `${formatLong(b.date)} · ${b.label}–${b.end_label}`),
      fact(t("studio.notes"), b.notes || t("studio.notesNone")),
      fact(t("studio.deposit"), b.deposit_ghs ? `${money(b.deposit_ghs)} · ${b.deposit_paid ? t("studio.depositPaid") : t("studio.depositNo")}` : t("deposit.askMina")),
      fact(t("studio.reference"), b.reference),
      fact(t("studio.status"), h("span", { class: `badge badge--${b.status}`, text: b.status.replace("_", "-") }))
    ),
    h(
      "div",
      { class: "drawer-actions" },
      active ? h("button", { class: "btn btn--primary btn--sm", type: "button", text: t("studio.complete"), onclick: () => { close(); setStatus(b.reference, "completed", t("studio.completed")); } }) : null,
      active ? h("button", { class: "btn btn--secondary btn--sm", type: "button", text: t("studio.reschedule"), onclick: () => openReschedule(b, reschedule) }) : null,
      active ? h("button", { class: "btn btn--secondary btn--sm", type: "button", text: t("studio.noShow"), onclick: () => { close(); confirmDialog(t("studio.confirmNoShow"), t("studio.yesNoShow"), () => setStatus(b.reference, "no_show", t("studio.noShowDone"))); } }) : null,
      active ? h("button", { class: "btn btn--danger btn--sm", type: "button", text: t("studio.cancel"), onclick: () => { close(); confirmDialog(t("studio.confirmCancel"), t("studio.yesCancel"), () => setStatus(b.reference, "cancelled", t("studio.cancelled"))); } }) : null,
      b.status === "completed"
        ? h("a", { class: "btn btn--secondary btn--sm", href: b.aftercare_url, target: "_blank", rel: "noopener", text: t("confirm.seeAftercare") })
        : null
    ),
    reschedule
  );
  close = openSheet({ title: `${b.service.name} · ${b.client_name}`, content, wide: true });
}

function openReschedule(b, host) {
  host.hidden = false;
  const dateInput = h("input", { class: "field__input field__input--sm", type: "date", id: "rs-date", value: b.date });
  const gridHost = h("div");
  host.replaceChildren(
    h("div", { class: "field" }, h("label", { class: "field__label", for: "rs-date", text: t("studio.pickDate") }), dateInput),
    h("p", { class: "text-muted text-small", text: t("studio.pickTime") }),
    gridHost
  );
  const load = async () => {
    gridHost.replaceChildren(slotGridSkeleton());
    try {
      const res = await get(`/studio/api/bookings/${encodeURIComponent(b.reference)}/availability?date=${dateInput.value}`);
      if (res.closed) {
        gridHost.replaceChildren(h("p", { class: "studio-banner", text: t("day.closed", { weekday: formatLong(dateInput.value).split(",")[0] }) }));
        return;
      }
      const current = dateInput.value === b.date ? b.start_min : null;
      gridHost.replaceChildren(
        slotGrid(res.slots, {
          selectedStart: current,
          provider: true,
          onPick: async (slot) => {
            if (slot.start_min === current) return;
            try {
              await post(`/studio/api/bookings/${encodeURIComponent(b.reference)}/reschedule`, { date: dateInput.value, start_min: slot.start_min });
              flash(t("studio.rescheduled", { when: `${formatDay(dateInput.value)} ${slot.label}` }));
            } catch (err) {
              fail(err);
              load();
            }
          },
        })
      );
    } catch (err) {
      fail(err);
    }
  };
  dateInput.addEventListener("change", load);
  load();
  dateInput.focus();
}

function openBlocked(bt) {
  let close = () => {};
  const content = h(
    "div",
    { class: "stack" },
    h("p", { class: "tabular", text: `${formatLong(bt.date)} · ${toLabel(bt.start_min)}–${toLabel(bt.end_min)}` }),
    bt.reason ? h("p", { text: bt.reason }) : null,
    h("button", {
      class: "btn btn--danger",
      type: "button",
      text: t("studio.removeBlock"),
      onclick: async () => {
        try {
          await del(`/studio/api/blocks/${encodeURIComponent(bt.id)}`);
          close();
          flash(t("studio.blockRemoved"));
        } catch (err) {
          fail(err);
        }
      },
    })
  );
  close = openSheet({ title: t("studio.blocked"), content });
}

function openBlockForm() {
  let close = () => {};
  const options = (selected) => {
    const out = [];
    for (let m = data.open_min; m <= data.close_min; m += data.step) {
      out.push(h("option", { value: m, selected: m === selected, text: toLabel(m) }));
    }
    return out;
  };
  const date = h("input", { class: "field__input", type: "date", id: "bt-date", value: data.date, required: true });
  const start = h("select", { class: "field__input", id: "bt-start" }, options(13 * 60));
  const end = h("select", { class: "field__input", id: "bt-end" }, options(14 * 60));
  const reason = h("input", { class: "field__input", id: "bt-reason", maxlength: "80", "aria-describedby": "bt-reason-help" });
  const error = h("p", { class: "field__error", role: "alert", hidden: true });
  const save = h("button", { class: "btn btn--primary", type: "submit", text: t("studio.blockSave") });
  const field = (id, label, input, help) =>
    h("div", { class: "field" }, h("label", { class: "field__label", for: id, text: label }), input, help ? h("p", { class: "field__help", id: `${id}-help`, text: help }) : null);
  const form = h(
    "form",
    { class: "stack" },
    field("bt-date", t("studio.blockDate"), date),
    h("div", { class: "cluster" }, field("bt-start", t("studio.blockStart"), start), field("bt-end", t("studio.blockEnd"), end)),
    field("bt-reason", t("studio.blockReason"), reason, t("studio.blockReasonHelp")),
    error,
    save
  );
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const s = Number(start.value);
    const en = Number(end.value);
    if (en <= s) {
      error.textContent = t("studio.blockOrder");
      error.hidden = false;
      return;
    }
    save.setAttribute("aria-busy", "true");
    try {
      await post("/studio/api/blocks", { date: date.value, start_min: s, end_min: en, reason: reason.value });
      close();
      if (date.value === data.date) flash(t("studio.blockSaved"));
      else window.location.assign(`/studio/?date=${date.value}`);
    } catch (err) {
      save.removeAttribute("aria-busy");
      fail(err);
    }
  });
  close = openSheet({ title: t("studio.blockTitle"), content: form });
}

// ------------------------------------------------------------ wiring (one delegated listener)

document.addEventListener("click", (e) => {
  const booking = e.target.closest("[data-ref]");
  if (booking && byRef.has(booking.dataset.ref)) return openBooking(byRef.get(booking.dataset.ref));
  const blocked = e.target.closest("[data-blocked]");
  if (blocked && blockedById.has(blocked.dataset.blocked)) return openBlocked(blockedById.get(blocked.dataset.blocked));
  if (e.target.closest('[data-action="block-time"]')) openBlockForm();
});

const jump = document.querySelector('[data-action="jump"]');
if (jump) jump.addEventListener("change", () => jump.value && window.location.assign(`/studio/?date=${jump.value}`));

showFlash();
