// Hold timer pill (DESIGN §10.8). Ticks every second; announces only at 1:00 and at expiry.
import { t } from "../copy.js";
import { announce, h } from "../utils/dom.js";
import { mmss } from "../utils/time.js";
import { icon } from "./icons.js";

/** holdTimer({expiresAtMs, onExpire}) -> {el, stop()} */
export function holdTimer({ expiresAtMs, onExpire }) {
  const text = h("span");
  const el = h("span", { class: "hold-timer" }, icon("clock", 16), text);
  let announcedMinute = false;
  let lastPulse = 0;
  let timer = null;

  const tick = () => {
    const remaining = (expiresAtMs - Date.now()) / 1000;
    text.textContent = t("hold.active", { "mm:ss": mmss(remaining) });
    if (remaining <= 60) {
      el.classList.add("hold-timer--low");
      if (!announcedMinute) {
        announcedMinute = true;
        announce(t("hold.oneMinute"));
      }
      // Gentle pulse once per 10 s (DESIGN §9).
      const bucket = Math.floor(remaining / 10);
      if (bucket !== lastPulse) {
        lastPulse = bucket;
        el.classList.remove("hold-timer--low");
        void el.offsetWidth;
        el.classList.add("hold-timer--low");
      }
    }
    if (remaining <= 0) {
      stop();
      if (onExpire) onExpire();
    }
  };
  const stop = () => {
    if (timer) window.clearInterval(timer);
    timer = null;
  };
  tick();
  timer = window.setInterval(tick, 1000);
  return { el, stop };
}
