// Outline icons, 1.5px stroke, round caps (DESIGN §8.1). Inline SVG so they inherit currentColor.
// Paths are static strings defined here (never user data).
const NS = "http://www.w3.org/2000/svg";

const PATHS = {
  sparkle: ["M12 3l1.8 5.2L19 10l-5.2 1.8L12 17l-1.8-5.2L5 10l5.2-1.8z", "M19 15l.7 2 2 .7-2 .7-.7 2-.7-2-2-.7 2-.7z"],
  calendar: ["M4 6.5h16v13H4z", "M4 10h16", "M8 4v4", "M16 4v4"],
  clock: ["M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z", "M12 7v5l3 2"],
  "droplet-off": ["M12 3s6 6.5 6 11a6 6 0 0 1-9.6 4.8", "M7.1 9.6C6.4 11 6 12.6 6 14", "M3 3l18 18"],
  moon: ["M20 14.5A8 8 0 1 1 9.5 4a6.5 6.5 0 0 0 10.5 10.5z"],
  brush: ["M14 4l6 6-8 8H6v-6z", "M4 20l2-2"],
  wind: ["M3 8h11a3 3 0 1 0-3-3", "M3 12h16a3 3 0 1 1-3 3", "M3 16h7"],
  hand: ["M8 13V5.5a1.5 1.5 0 0 1 3 0V11", "M11 10.5V4.5a1.5 1.5 0 0 1 3 0V11", "M14 10.5V6a1.5 1.5 0 0 1 3 0v7a7 7 0 0 1-7 7h-.5A6.5 6.5 0 0 1 4 15l-.8-2.4a1.5 1.5 0 0 1 2.8-1L8 14"],
  phone: ["M5 4h4l2 5-2.5 1.5a11 11 0 0 0 5 5L15 13l5 2v4a1 1 0 0 1-1 1A16 16 0 0 1 4 5a1 1 0 0 1 1-1z"],
  whatsapp: ["M4 20l1.3-4A8 8 0 1 1 8 18.7z", "M9 9.5c0 3 2.5 5.5 5.5 5.5l1-1.5-2-1-1 1c-1-.5-1.5-1-2-2l1-1-1-2z"],
  check: ["M5 12.5l4.5 4.5L19 7.5"],
  x: ["M6 6l12 12", "M18 6L6 18"],
  "arrow-left": ["M19 12H5", "M11 6l-6 6 6 6"],
  "arrow-right": ["M5 12h14", "M13 6l6 6-6 6"],
  "chevron-left": ["M15 6l-6 6 6 6"],
  "chevron-right": ["M9 6l6 6-6 6"],
  info: ["M12 21a9 9 0 1 0 0-18 9 9 0 0 0 0 18z", "M12 11v5", "M12 8h.01"],
  menu: ["M4 7h16", "M4 12h16", "M4 17h16"],
  send: ["M4 12l16-8-6 16-2.5-6.5z", "M11.5 13.5L20 4"],
  copy: ["M9 9h11v11H9z", "M5 15H4V4h11v1"],
  map: ["M12 21s7-6.2 7-12a7 7 0 0 0-14 0c0 5.8 7 12 7 12z", "M12 11.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z"],
  alert: ["M12 3l9.5 17h-19z", "M12 10v4", "M12 17h.01"],
  eye: ["M2 12s3.6-6 10-6 10 6 10 6-3.6 6-10 6S2 12 2 12z", "M12 14.5a2.5 2.5 0 1 0 0-5 2.5 2.5 0 0 0 0 5z"],
  wifi: ["M2 8.5a15 15 0 0 1 20 0", "M5 12a10 10 0 0 1 14 0", "M8.5 15.5a5 5 0 0 1 7 0", "M12 19h.01"],
};

export function icon(name, size = 20, label = "") {
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 24 24");
  svg.setAttribute("width", String(size));
  svg.setAttribute("height", String(size));
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.5");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  if (label) {
    svg.setAttribute("role", "img");
    svg.setAttribute("aria-label", label);
  } else {
    svg.setAttribute("aria-hidden", "true");
    svg.setAttribute("focusable", "false");
  }
  for (const d of PATHS[name] || PATHS.info) {
    const path = document.createElementNS(NS, "path");
    path.setAttribute("d", d);
    svg.append(path);
  }
  return svg;
}

/** Thin-line eye illustration for image placeholders (DESIGN §8.3). */
export function eyeIllustration() {
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 120 60");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "1.2");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("aria-hidden", "true");
  const parts = [
    "M8 34 C 30 10, 90 10, 112 34",
    "M8 34 C 30 52, 90 52, 112 34",
    "M60 44 a 10 10 0 1 0 0.01 0",
    "M18 26 L 12 16", "M28 20 L 24 9", "M40 15 L 38 4", "M52 13 L 52 2",
    "M64 13 L 66 2", "M76 15 L 80 4", "M88 19 L 94 9", "M100 25 L 108 16",
  ];
  for (const d of parts) {
    const p = document.createElementNS(NS, "path");
    p.setAttribute("d", d);
    svg.append(p);
  }
  return svg;
}

/** Animated check for the confirmation screen. */
export function checkMark() {
  const svg = document.createElementNS(NS, "svg");
  svg.setAttribute("viewBox", "0 0 64 64");
  svg.setAttribute("class", "check-mark");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "2.5");
  svg.setAttribute("stroke-linecap", "round");
  svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("aria-hidden", "true");
  const circle = document.createElementNS(NS, "circle");
  circle.setAttribute("cx", "32");
  circle.setAttribute("cy", "32");
  circle.setAttribute("r", "29");
  const path = document.createElementNS(NS, "path");
  path.setAttribute("d", "M20 33l8 8 16-17");
  svg.append(circle, path);
  return svg;
}
