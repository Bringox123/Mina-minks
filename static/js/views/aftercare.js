// Aftercare #/aftercare/:ref (DESIGN §11.9, IMPLEMENTATION §12). Dates are computed server-side.
import { api } from "../api.js";
import { t } from "../copy.js";
import { icon } from "../components/icons.js";
import { media } from "../components/media.js";
import { navigate, setTitle } from "../router.js";
import { aftercareTicks, getState, loadCatalog, setAftercareTicks, setState } from "../store.js";
import { h } from "../utils/dom.js";
import { money } from "../utils/format.js";
import { daysBetween, formatDay, formatDayMonth, splitLocalDateTime, toLabel, todayISO } from "../utils/time.js";
import { errorState, pageHead } from "./shared.js";

let alive = false;

export async function render(root, params, query) {
  alive = true;
  setTitle(t("aftercare.title"));
  const last = getState().lastBooking;
  if (!params.ref) {
    if (last) navigate(`/aftercare/${last.reference}`, { replace: true });
    else navigate("/my-booking", { replace: true });
    return;
  }
  const ref = params.ref.toUpperCase();
  const creds = {
    key: query.key || (last && last.reference === ref ? last.key : ""),
    phone: query.key ? "" : last && last.reference === ref ? last.phone : "",
  };
  const wrap = h("div", { class: "container stack stack--lg", style: { "max-width": "640px" } }, h("div", { class: "skeleton skeleton--card" }));
  root.append(wrap);
  if (!creds.key && !creds.phone) {
    navigate(`/booking/${ref}`, { replace: true }); // asks for the phone
    return;
  }
  try {
    const [{ booking }, catalog] = await Promise.all([api.booking(ref, creds), loadCatalog()]);
    if (!alive) return;
    setState({ lastBooking: { reference: booking.reference, key: booking.key, phone: creds.phone || (last && last.phone) || "" } });
    wrap.replaceChildren(...renderAftercare(booking, catalog));
  } catch (err) {
    if (!alive) return;
    if (err.status === 404) navigate(`/booking/${ref}`, { replace: true });
    else wrap.replaceChildren(errorState(t("error.generic"), () => navigate(`/aftercare/${ref}`)));
  }
}

function renderAftercare(b, catalog) {
  const care = b.aftercare;
  const dry = splitLocalDateTime(care.keep_dry_until);
  const { start, end } = care.refill_window;
  const today = todayISO();
  const nodes = [];

  nodes.push(
    pageHead({
      eyebrow: t("aftercare.eyebrow", { service: b.service.name, date: formatDayMonth(b.date) }),
      title: t("aftercare.title"),
      sub:
        b.service && b.service.image
          ? h(
              "p",
              { class: "service-line" },
              h("span", { class: "service-line__thumb" }, media({ src: b.service.image, alt: "", ratio: "1x1" })),
              `${b.service.name} · ${formatDay(b.date)}`
            )
          : null,
    })
  );
  if (b.date > today || (b.status !== "completed" && b.date === today)) nodes.push(h("p", { class: "notice", text: t("aftercare.notYet") }));

  nodes.push(h("p", { class: "keep-dry" }, icon("droplet-off", 28), t("aftercare.keepDry", { date: formatDay(dry.date), time: toLabel(dry.minutes) })));

  // Checklist (ticks are just for her, saved on this device).
  const ticked = new Set(aftercareTicks(b.reference));
  const list = h("ul", { class: "care-list" });
  for (const item of (catalog.aftercare || []).filter((a) => a.key !== "dry")) {
    const box = h("input", { type: "checkbox", checked: ticked.has(item.key) });
    box.addEventListener("change", () => {
      if (box.checked) ticked.add(item.key);
      else ticked.delete(item.key);
      setAftercareTicks(b.reference, [...ticked]);
    });
    list.append(h("li", {}, h("label", { class: "checkbox" }, box, h("span", { class: "care-list__icon" }, icon(item.icon, 20)), h("span", { text: item.text }))));
  }
  nodes.push(
    h(
      "section",
      { class: "stack stack--sm" },
      h("h2", { text: t("aftercare.checklist") }),
      list,
      h("p", { class: "text-muted text-small", text: t("aftercare.checklistNote") })
    )
  );

  // Refill window: a bar from the appointment day to the end of the window.
  const total = Math.max(1, daysBetween(b.date, end));
  const pct = (iso) => `${Math.min(100, Math.max(0, (daysBetween(b.date, iso) / total) * 100))}%`;
  const windowStartPct = pct(start);
  nodes.push(
    h(
      "section",
      { class: "stack" },
      h("h2", { text: t("aftercare.windowTitle") }),
      h("p", { class: "tabular", text: t("aftercare.window", { start: formatDayMonth(start), end: formatDayMonth(end) }) }),
      h(
        "div",
        { class: "refill-bar", role: "img", "aria-label": t("aftercare.window", { start: formatDayMonth(start), end: formatDayMonth(end) }) },
        h("span", { class: "refill-bar__window", style: { left: windowStartPct, right: "0" } }),
        h("span", { class: "refill-bar__now", style: { left: pct(today) } })
      ),
      h("div", { class: "refill-bar__labels", "aria-hidden": "true" }, h("span", { text: formatDayMonth(b.date) }), h("span", { text: t("aftercare.today") }), h("span", { text: formatDayMonth(end) })),
      care.refill_late ? h("p", { class: "notice", role: "status", text: t("aftercare.late") }) : null,
      h("p", { class: "text-muted text-small", text: t("aftercare.refillRule") }),
      care.refill_ask_mina ? h("p", { class: "text-muted text-small", text: t("aftercare.askMina") }) : null
    )
  );

  // Book your refill -> timetable for the matching refill, strip starting at day 14.
  const refills = care.refill_services
    .map((slug) => catalog.services.find((s) => s.slug === slug))
    .filter(Boolean);
  const from = start > today ? start : today;
  nodes.push(
    h(
      "div",
      { class: "cluster" },
      refills.map((s, i) =>
        h("a", {
          class: `btn ${i === 0 ? "btn--primary" : "btn--secondary"}`,
          href: `#/book/${s.slug}?from=${from}`,
          text: refills.length > 1 ? `${t("cta.refill")}: ${s.name}` : t("cta.refill"),
        })
      )
    )
  );
  if (catalog.aftercare_kit) {
    nodes.push(
      h(
        "div",
        { class: "aftercare-kit" },
        catalog.aftercare_kit.image
          ? h("div", { class: "summary__thumb" }, media({ src: catalog.aftercare_kit.image, alt: catalog.aftercare_kit.name, ratio: "1x1" }))
          : null,
        h(
          "div",
          { class: "stack stack--sm" },
          h("strong", { text: t("aftercare.kit", { price: money(catalog.aftercare_kit.price_ghs) }) }),
          h("p", { class: "text-muted text-small", text: t("aftercare.kitSub") })
        )
      )
    );
  }
  return nodes;
}

export function destroy() {
  alive = false;
}
