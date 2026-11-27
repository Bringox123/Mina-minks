// Confirmation / booking view #/booking/:ref (DESIGN §11.8, §11.10).
// Access needs the signed key (from the confirm response or a link) or the phone number.
import { api } from "../api.js";
import { config } from "../config.js";
import { t } from "../copy.js";
import { checkMark, icon } from "../components/icons.js";
import { media } from "../components/media.js";
import { showToast } from "../components/toast.js";
import { navigate, setTitle } from "../router.js";
import { getState, setState } from "../store.js";
import { h } from "../utils/dom.js";
import { money, whatsappLink } from "../utils/format.js";
import { formatLong, splitLocalDateTime, toLabel } from "../utils/time.js";
import { errorState, pageHead } from "./shared.js";

let alive = false;

export async function render(root, params, query) {
  alive = true;
  setTitle(t("confirm.lookupTitle"));
  const ref = params.ref.toUpperCase();
  const last = getState().lastBooking;
  const creds = {
    key: query.key || (last && last.reference === ref ? last.key : ""),
    phone: query.key ? "" : last && last.reference === ref ? last.phone : "",
  };
  const wrap = h("div", { class: "container stack stack--lg", style: { "max-width": "640px" } }, h("div", { class: "skeleton skeleton--card" }));
  root.append(wrap);

  if (!creds.key && !creds.phone) {
    wrap.replaceChildren(phonePrompt(ref, (phone) => load({ phone })));
    return;
  }
  await load(creds);

  async function load(c) {
    try {
      const { booking } = await api.booking(ref, c);
      if (!alive) return;
      if (c.phone || c.key) setState({ lastBooking: { reference: booking.reference, key: booking.key, phone: c.phone || (last && last.phone) || "" } });
      wrap.replaceChildren(...renderBooking(booking, query.new === "1"));
      const heading = wrap.querySelector("h1");
      if (heading) {
        heading.setAttribute("tabindex", "-1");
        heading.focus();
      }
    } catch (err) {
      if (!alive) return;
      if (err.status === 404) {
        wrap.replaceChildren(pageHead({ title: t("confirm.notFound") }), phonePrompt(ref, (phone) => load({ phone })));
      } else {
        wrap.replaceChildren(errorState(err.code === "NETWORK" ? t("error.network") : t("error.generic"), () => load(c)));
      }
    }
  }
}

function phonePrompt(ref, onSubmit) {
  const input = h("input", { class: "field__input", id: "confirm-phone", type: "tel", inputmode: "tel", autocomplete: "tel", required: true });
  const form = h(
    "form",
    { class: "stack" },
    h("p", { text: t("confirm.needPhone") }),
    h("div", { class: "field" }, h("label", { class: "field__label", for: "confirm-phone", text: t("details.phone") }), input),
    h("button", { class: "btn btn--primary", type: "submit", text: t("confirm.show") })
  );
  form.addEventListener("submit", (e) => {
    e.preventDefault();
    if (input.value.trim()) onSubmit(input.value.trim());
  });
  return h("div", { class: "stack" }, pageHead({ title: t("confirm.lookupTitle"), eyebrow: ref }), form);
}

function renderBooking(b, isNew) {
  setTitle(isNew ? t("confirm.titleNoName") : t("confirm.lookupTitle"));
  const range = `${b.label}–${b.end_label}`;
  const nodes = [];
  if (isNew && b.status === "confirmed") nodes.push(h("div", { style: { "padding-top": "32px" } }, checkMark()));
  nodes.push(
    pageHead({
      title: isNew ? (b.first_name ? t("confirm.title", { firstName: b.first_name }) : t("confirm.titleNoName")) : t("confirm.lookupTitle"),
    })
  );

  if (b.status !== "confirmed" && b.status !== "pending") {
    nodes.push(
      h(
        "div",
        { class: "notice", role: "status" },
        t(`confirm.status.${b.status}`),
        b.status === "completed" ? [" ", h("a", { class: "link", href: `#/aftercare/${b.reference}?key=${encodeURIComponent(b.key)}`, text: t("confirm.seeAftercare") })] : null
      )
    );
  }

  const copyBtn = h("button", { class: "btn btn--ghost btn--sm", type: "button", "aria-label": `${t("confirm.copy")} ${b.reference}` }, icon("copy", 16), t("confirm.copy"));
  copyBtn.addEventListener("click", async () => {
    try {
      await navigator.clipboard.writeText(b.reference);
      showToast(t("confirm.copied"));
    } catch {
      /* clipboard blocked: the code is on screen anyway */
    }
  });
  nodes.push(
    h(
      "div",
      { class: "stack stack--sm" },
      h("p", { class: "eyebrow", text: t("confirm.reference") }),
      h("p", { class: "reference" }, h("span", { class: "reference__code", text: b.reference }), copyBtn)
    )
  );

  nodes.push(
    h(
      "div",
      { class: "summary" },
      h(
        "div",
        { class: "summary__head" },
        b.service.image ? h("div", { class: "summary__thumb" }, media({ src: b.service.image, alt: "", ratio: "1x1" })) : null,
        h(
          "div",
          {},
          h("h2", { class: "service-card__title", text: b.service.name }),
          h("p", { class: "tabular", text: `${formatLong(b.date)} · ${range}` })
        )
      ),
      h(
        "div",
        { class: "summary__row" },
        h("span", { text: t("confirm.studio") }),
        h("a", { class: "link", href: "https://maps.google.com/?q=Accra%2C%20Ghana", target: "_blank", rel: "noopener" }, icon("map", 16), t("confirm.map"))
      ),
      h(
        "div",
        { class: "summary__row" },
        h("span", { text: b.deposit_ghs ? t("confirm.depositPaid", { amount: money(b.deposit_ghs) }) : t("deposit.askMina") }),
        h("strong", { text: money(b.price_ghs) })
      )
    )
  );

  const wa = whatsappLink(config.whatsapp, `${t("wa.hello")} (${b.reference})`);
  nodes.push(
    h(
      "div",
      { class: "cluster" },
      h("button", { class: "btn btn--secondary", type: "button", onclick: () => downloadIcs(b) }, icon("calendar", 18), t("confirm.calendar")),
      h("a", { class: "btn btn--secondary", href: wa, target: "_blank", rel: "noopener" }, icon("whatsapp", 18), t("cta.whatsapp"))
    )
  );

  if (b.status === "confirmed" || b.status === "pending") {
    const until = splitLocalDateTime(b.changes_allowed_until);
    nodes.push(
      h(
        "section",
        { class: "stack stack--sm" },
        h("h2", { text: t("confirm.before") }),
        h(
          "ul",
          { class: "tips" },
          h("li", { text: t("confirm.tip1") }),
          h("li", { text: t("confirm.tip2") }),
          h("li", { text: t("confirm.tip3", { when: `${formatLong(until.date)} ${toLabel(until.minutes)}` }) })
        ),
        h("p", { class: "text-muted text-small", text: t("confirm.sampleTips") })
      )
    );
    nodes.push(
      h(
        "section",
        { class: "stack stack--sm" },
        b.can_change
          ? h(
              "div",
              { class: "cluster" },
              h("a", { class: "btn btn--secondary btn--sm", href: whatsappLink(config.whatsapp, t("wa.change", { ref: b.reference })), target: "_blank", rel: "noopener", text: t("confirm.changeTime") }),
              h("a", { class: "btn btn--danger btn--sm", href: whatsappLink(config.whatsapp, t("wa.cancel", { ref: b.reference })), target: "_blank", rel: "noopener", text: t("confirm.cancel") })
            )
          : null,
        h("p", { class: "text-muted text-small", text: b.can_change ? t("confirm.changeNote") : t("confirm.tooLate") })
      )
    );
    if (isNew) nodes.push(h("p", { class: "notice", text: t("confirm.save") }));
  }
  nodes.push(h("button", { class: "btn btn--primary", type: "button", style: { "align-self": "flex-start" }, text: t("cta.home"), onclick: () => navigate("/") }));
  return nodes;
}

/** .ics generated client-side (IMPLEMENTATION §18). Studio time is UTC+0, so local == UTC. */
function downloadIcs(b) {
  const stamp = (date, minutes) => `${date.replace(/-/g, "")}T${toLabel(minutes).replace(":", "")}00Z`;
  const now = new Date().toISOString().replace(/[-:]/g, "").replace(/\.\d+Z$/, "Z");
  const lines = [
    "BEGIN:VCALENDAR",
    "VERSION:2.0",
    "PRODID:-//Mina Minks//Booking prototype//EN",
    "BEGIN:VEVENT",
    `UID:${b.reference}@minaminks.prototype`,
    `DTSTAMP:${now}`,
    `DTSTART:${stamp(b.date, b.start_min)}`,
    `DTEND:${stamp(b.date, b.service_end_min)}`,
    `SUMMARY:${b.service.name} · ${t("brand.name")}`,
    `DESCRIPTION:${t("confirm.reference")} ${b.reference}`,
    `LOCATION:${t("confirm.studio")}`,
    "END:VEVENT",
    "END:VCALENDAR",
  ];
  const blob = new Blob([lines.join("\r\n")], { type: "text/calendar" });
  const url = URL.createObjectURL(blob);
  const a = h("a", { href: url, download: `${b.reference}.ics` });
  document.body.append(a);
  a.click();
  a.remove();
  window.setTimeout(() => URL.revokeObjectURL(url), 1000);
}

export function destroy() {
  alive = false;
}
