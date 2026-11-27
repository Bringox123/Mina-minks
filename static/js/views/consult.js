// #/consult: the AI consultant as a full page (DESIGN §11.5).
import * as chat from "../chat.js";
import { t } from "../copy.js";
import { chatPanel } from "../components/chatPanel.js";
import { navigate, setTitle } from "../router.js";
import { getState, setState, subscribe } from "../store.js";

let unsubscribe = null;

export function render(root) {
  setTitle(t("chat.title"));
  chat.ensureGreeting();
  const panel = chatPanel({
    variant: "page",
    onSend: (text) => chat.send(text),
    onChip: (text) => chat.handleChip(text),
    onBook: (slug) => navigate(`/book/${slug}`),
    onLooks: (service) => {
      const style = chat.styleFor(service);
      navigate(style ? `/looks?style=${style}` : "/looks");
    },
    onCompare: (a, b) => {
      setState({ compare: [a, b] });
      navigate("/services?compare=1");
    },
    onRetry: () => chat.retry(),
  });
  root.style.paddingBottom = "0";
  root.append(panel.el);
  panel.update(getState().chat);
  unsubscribe = subscribe((state, patch) => {
    if ("chat" in patch) panel.update(state.chat);
  });
}

export function destroy() {
  if (unsubscribe) unsubscribe();
  unsubscribe = null;
  const main = document.getElementById("main");
  if (main) main.style.removeProperty("padding-bottom");
}
