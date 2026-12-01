// Outils de couleur proches de QColor.lighter / darker (Qt), pour le canvas.

export const TITLE_FONT = "Georgia, 'Times New Roman', serif";
export const NUM_FONT = "Bahnschrift, 'DIN Alternate', 'Segoe UI', 'Arial Narrow', Arial, sans-serif";
export const BODY_FONT = "'Segoe UI', system-ui, -apple-system, Roboto, Arial, sans-serif";

export const font = (px, family = NUM_FONT, bold = true) =>
  `${bold ? "bold " : ""}${Math.max(6, Math.round(px))}px ${family}`;

function hexToRgb(hex) {
  let h = hex.replace("#", "");
  if (h.length === 3) h = h.split("").map((c) => c + c).join("");
  return [parseInt(h.slice(0, 2), 16), parseInt(h.slice(2, 4), 16), parseInt(h.slice(4, 6), 16)];
}

function rgbToHsv(r, g, b) {
  const max = Math.max(r, g, b), min = Math.min(r, g, b);
  const d = max - min;
  let h = 0;
  if (d) {
    if (max === r) h = ((g - b) / d) % 6;
    else if (max === g) h = (b - r) / d + 2;
    else h = (r - g) / d + 4;
    h *= 60;
    if (h < 0) h += 360;
  }
  return [h, max ? (d / max) * 255 : 0, max];
}

function hsvToRgb(h, s, v) {
  s /= 255; v /= 255;
  const c = v * s;
  const x = c * (1 - Math.abs(((h / 60) % 2) - 1));
  const m = v - c;
  let rgb;
  if (h < 60) rgb = [c, x, 0];
  else if (h < 120) rgb = [x, c, 0];
  else if (h < 180) rgb = [0, c, x];
  else if (h < 240) rgb = [0, x, c];
  else if (h < 300) rgb = [x, 0, c];
  else rgb = [c, 0, x];
  return rgb.map((u) => Math.round((u + m) * 255));
}

const toHex = ([r, g, b]) => "#" + [r, g, b].map((u) => Math.max(0, Math.min(255, u)).toString(16).padStart(2, "0")).join("");

export function lighter(hex, factor = 150) {
  let [h, s, v] = rgbToHsv(...hexToRgb(hex));
  v = (v * factor) / 100;
  if (v > 255) {
    s -= v - 255;
    if (s < 0) s = 0;
    v = 255;
  }
  return toHex(hsvToRgb(h, s, v));
}

export function darker(hex, factor = 200) {
  const [h, s, v] = rgbToHsv(...hexToRgb(hex));
  return toHex(hsvToRgb(h, s, (v * 100) / factor));
}

export function rgba(hex, alpha) {
  const [r, g, b] = hexToRgb(hex);
  return `rgba(${r},${g},${b},${alpha})`;
}

export function roundRect(ctx, x, y, w, h, r) {
  ctx.beginPath();
  if (ctx.roundRect) ctx.roundRect(x, y, w, h, r);
  else {
    ctx.moveTo(x + r, y);
    ctx.arcTo(x + w, y, x + w, y + h, r);
    ctx.arcTo(x + w, y + h, x, y + h, r);
    ctx.arcTo(x, y + h, x, y, r);
    ctx.arcTo(x, y, x + w, y, r);
    ctx.closePath();
  }
}

/** Prépare un canvas net sur les écrans haute densité ; renvoie le contexte. */
export function setupCanvas(canvas, w, h) {
  const dpr = Math.min(3, (typeof window !== "undefined" && window.devicePixelRatio) || 1);
  canvas.width = Math.round(w * dpr);
  canvas.height = Math.round(h * dpr);
  canvas.style.width = w + "px";
  canvas.style.height = h + "px";
  const ctx = canvas.getContext("2d");
  ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  return ctx;
}
