import { t } from "../copy.js";
import { setTitle } from "../router.js";
import { h } from "../utils/dom.js";
import { pageHead } from "./shared.js";

export function render(root) {
  setTitle(t("notFound.title"));
  root.append(
    h(
      "div",
      { class: "container stack" },
      pageHead({ title: t("notFound.title"), sub: h("p", { class: "lede", text: t("notFound.sub") }) }),
      h("div", { class: "cluster" }, h("a", { class: "btn btn--primary", href: "#/", text: t("cta.home") }), h("a", { class: "btn btn--secondary", href: "#/looks", text: t("cta.seeLooks") }))
    )
  );
}

export function destroy() {}
