// My booking #/my-booking (DESIGN §11.10): reference + phone -> booking view.
import { api } from "../api.js";
import { t } from "../copy.js";
import { icon } from "../components/icons.js";
import { navigate, setTitle } from "../router.js";
import { getState, setState } from "../store.js";
import { h } from "../utils/dom.js";
import { looksLikeGhanaPhone } from "../utils/format.js";
import { pageHead } from "./shared.js";

export function render(root) {
  setTitle(t("lookup.title"));
  const last = getState().lastBooking;
  const draft = getState().draftDetails;
  const ref = h("input", { class: "field__input", id: "lookup-ref", autocomplete: "off", autocapitalize: "characters", required: true, value: last ? last.reference : "", "aria-describedby": "lookup-ref-help" });
  const phone = h("input", { class: "field__input", id: "lookup-phone", type: "tel", inputmode: "tel", autocomplete: "tel", required: true, value: (last && last.phone) || draft.phone || "" });
  const error = h("p", { class: "field__error", role: "alert", hidden: true });
  const submit = h("button", { class: "btn btn--primary", type: "submit", text: t("lookup.submit") });

  const form = h(
    "form",
    { class: "stack stack--lg", novalidate: true },
    h("div", { class: "field" }, h("label", { class: "field__label", for: "lookup-ref", text: t("lookup.ref") }), ref, h("p", { class: "field__help", id: "lookup-ref-help", text: t("lookup.refHelp") })),
    h("div", { class: "field" }, h("label", { class: "field__label", for: "lookup-phone", text: t("details.phone") }), phone),
    error,
    submit
  );
  form.addEventListener("submit", async (e) => {
    e.preventDefault();
    const reference = ref.value.trim().toUpperCase();
    const number = phone.value.trim();
    const showError = (msg) => {
      error.replaceChildren(icon("alert", 16), msg);
      error.hidden = false;
    };
    if (!reference) return showError(t("lookup.notFound"));
    if (!looksLikeGhanaPhone(number)) return showError(t("form.phone.error"));
    submit.setAttribute("aria-busy", "true");
    submit.disabled = true;
    try {
      const { booking } = await api.booking(reference, { phone: number });
      setState({ lastBooking: { reference: booking.reference, key: booking.key, phone: number } });
      navigate(`/booking/${booking.reference}`);
    } catch (err) {
      showError(err.status === 404 ? t("lookup.notFound") : err.code === "NETWORK" ? t("error.network") : t("error.generic"));
    } finally {
      submit.removeAttribute("aria-busy");
      submit.disabled = false;
    }
  });

  root.append(h("div", { class: "container", style: { "max-width": "560px" } }, pageHead({ title: t("lookup.title"), sub: h("p", { class: "text-muted", text: t("lookup.sub") }) }), form));
}

export function destroy() {}
