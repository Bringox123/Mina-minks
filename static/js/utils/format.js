// Pure display formatting (DESIGN §3.2).
import { t } from "../copy.js";

const THIN_SPACE = " ";

/** "280.00" -> "GH₵ 280"; null -> "Ask Mina"; "0.00" -> "Free" */
export function money(value) {
  if (value === null || value === undefined || value === "") return t("services.askMina");
  const n = Number(value);
  if (!Number.isFinite(n)) return t("services.askMina");
  if (n === 0) return t("services.free");
  const text = Number.isInteger(n) ? n.toLocaleString("en-GB") : n.toLocaleString("en-GB", { minimumFractionDigits: 2 });
  return `GH₵${THIN_SPACE}${text}`;
}

/** 90 -> "1 h 30 min" */
export function duration(minutes) {
  const h = Math.floor(minutes / 60);
  const m = minutes % 60;
  if (h && m) return t("duration.hm", { h, m });
  if (h) return t("duration.h", { h });
  return t("duration.m", { m });
}

export function upkeep(level) {
  return t(`services.upkeep.${level}`) || level;
}

/** Ghana number tidy-up for display while typing is left to the server; this only validates shape. */
export function looksLikeGhanaPhone(raw) {
  let digits = String(raw || "").replace(/\D+/g, "");
  if (digits.startsWith("00233")) digits = digits.slice(5);
  else if (digits.startsWith("233") && digits.length === 12) digits = digits.slice(3);
  else if (digits.startsWith("0") && digits.length === 10) digits = digits.slice(1);
  return /^[235]\d{8}$/.test(digits);
}

export function whatsappLink(number, text) {
  const base = `https://wa.me/${String(number || "").replace(/\D+/g, "")}`;
  return text ? `${base}?text=${encodeURIComponent(text)}` : base;
}
