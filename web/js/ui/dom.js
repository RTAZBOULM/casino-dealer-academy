// Petits outils DOM et composants partagés (équivalent de ui/widgets.py).
import { fmtTime } from "../core/num.js";

/** h("div.panel.gold", {onclick}, enfants...) */
export function h(tag, attrs = null, ...children) {
  const [name, ...classes] = tag.split(".");
  const el = document.createElement(name || "div");
  if (classes.length) el.className = classes.join(" ");
  if (attrs && (typeof attrs !== "object" || attrs instanceof Node || Array.isArray(attrs))) {
    children.unshift(attrs);
    attrs = null;
  }
  if (attrs) {
    for (const [k, v] of Object.entries(attrs)) {
      if (v === null || v === undefined || v === false) continue;
      if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
      else if (k === "style" && typeof v === "object") Object.assign(el.style, v);
      else if (k === "class") el.className += (el.className ? " " : "") + v;
      else if (k === "html") el.innerHTML = v;
      else if (v === true) el.setAttribute(k, "");
      else el.setAttribute(k, v);
    }
  }
  append(el, children);
  return el;
}

function append(el, children) {
  for (const c of children.flat(Infinity)) {
    if (c === null || c === undefined || c === false) continue;
    el.append(c instanceof Node ? c : document.createTextNode(String(c)));
  }
}

export function clear(el, ...children) {
  el.replaceChildren();
  append(el, children);
  return el;
}

export function button(text, kind = "", onclick = null, attrs = {}) {
  return h(`button.btn${kind ? "." + kind.split(" ").join(".") : ""}`, { type: "button", onclick, ...attrs }, text);
}

export { fmtTime };

/** Groupe de boutons exclusifs. options : [[valeur, libellé], ...] */
export class Segmented {
  constructor(options, value, onchange = null, vertical = false) {
    this.onchange = onchange;
    this.el = h(`div.seg${vertical ? ".vertical" : ""}`);
    this.buttons = new Map();
    for (const [v, label] of options) {
      const b = h("button", { type: "button", onclick: () => this.set(v, true) }, label);
      this.buttons.set(v, b);
      this.el.append(b);
    }
    this.set(value);
  }
  set(v, user = false) {
    this.value = v;
    for (const [k, b] of this.buttons) b.classList.toggle("on", k === v);
    if (user && this.onchange) this.onchange(v);
  }
  setEnabled(on) { for (const b of this.buttons.values()) b.disabled = !on; }
}

/** Zone de retour pédagogique (ok / ko / warn / info). */
export class Feedback {
  constructor() { this.el = h("div.feedback.empty"); this.clear(); }
  show(text, kind = "info") {
    this.el.className = `feedback ${kind}`;
    this.el.textContent = text;
  }
  clear() { this.el.className = "feedback empty"; this.el.textContent = " "; }
}

export class StatTile {
  constructor(label, value = "—") {
    this.v = h("div.v", value);
    this.el = h("div.stat-tile", this.v, h("div.k", label));
  }
  set(value) { this.v.textContent = value; return this; }
}

export class Bar {
  constructor(kind = "") {
    this.fill = h("i");
    this.el = h(`div.bar${kind ? "." + kind : ""}`, this.fill);
  }
  set(fraction) { this.fill.style.width = `${Math.max(0, Math.min(1, fraction)) * 100}%`; return this; }
  color(c) { this.fill.style.background = c; return this; }
}

/** Chronomètre mm:ss,d piloté par requestAnimationFrame. */
export class Chronometer {
  constructor() { this.el = h("div.chrono", "00:00,0"); this.start0 = null; this.raf = null; this.value = 0; }
  start() {
    this.stop();
    this.start0 = performance.now();
    const tick = () => {
      this.value = (performance.now() - this.start0) / 1000;
      this.el.textContent = fmtTime(this.value);
      this.raf = requestAnimationFrame(tick);
    };
    tick();
  }
  stop() {
    if (this.raf) cancelAnimationFrame(this.raf);
    this.raf = null;
    if (this.start0 !== null) this.value = (performance.now() - this.start0) / 1000;
    return this.value;
  }
  reset() { this.stop(); this.start0 = null; this.value = 0; this.el.textContent = "00:00,0"; }
  get elapsed() { return this.start0 === null ? 0 : (this.raf ? (performance.now() - this.start0) / 1000 : this.value); }
}

/** En-tête d'écran avec bouton retour. */
export function screenHeader(title, subtitle, onBack, ...right) {
  return h("div.screen-header",
    button("← Menu", "ghost", onBack, { title: "Retour au menu (Échap)" }),
    h("div.titles", h("h1", title), subtitle ? h("p", subtitle) : null),
    ...right);
}

/** Boîte de confirmation ; renvoie une promesse booléenne. */
export function confirmBox(title, text, okLabel = "Confirmer", cancelLabel = "Annuler", danger = false) {
  return new Promise((resolve) => {
    const close = (v) => { back.remove(); document.removeEventListener("keydown", onKey, true); resolve(v); };
    const onKey = (e) => {
      if (e.key === "Escape") { e.stopPropagation(); e.preventDefault(); close(false); }
    };
    const ok = button(okLabel, danger ? "danger" : "primary", () => close(true));
    const back = h("div.modal-back", { onclick: (e) => { if (e.target === back) close(false); } },
      h("div.modal", h("h3", title), h("p", text),
        h("div.row", button(cancelLabel, "", () => close(false)), ok)));
    document.body.append(back);
    document.addEventListener("keydown", onKey, true);
    ok.focus();
  });
}

export function toast(text, ms = 2600) {
  const t = h("div.toast", text);
  document.body.append(t);
  setTimeout(() => t.remove(), ms);
}

/** Anneau de score (0–100) dessiné en SVG. */
export function scoreRing(score, size = 150, color = null) {
  const r = size / 2 - 10, c = 2 * Math.PI * r;
  const col = color || (score >= 80 ? "var(--ok)" : score >= 50 ? "var(--gold)" : "var(--ko)");
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg");
  svg.setAttribute("width", size);
  svg.setAttribute("height", size);
  svg.classList.add("score-ring");
  svg.innerHTML =
    `<circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="#1B2420" stroke-width="12"/>` +
    `<circle cx="${size / 2}" cy="${size / 2}" r="${r}" fill="none" stroke="${col}" stroke-width="12" stroke-linecap="round"` +
    ` stroke-dasharray="${(c * score) / 100} ${c}" transform="rotate(-90 ${size / 2} ${size / 2})"/>` +
    `<text x="50%" y="50%" text-anchor="middle" dominant-baseline="central" fill="#ECE6D6"` +
    ` font-family="Bahnschrift, Segoe UI, sans-serif" font-size="${size * 0.26}" font-weight="bold">${score}</text>`;
  return svg;
}

/** Tableau de données. cols : [[libellé, classe?], ...], rows : tableaux de cellules. */
export function dataTable(cols, rows) {
  return h("table.data",
    h("thead", h("tr", cols.map(([l, c]) => h("th", c ? { class: c } : null, l)))),
    h("tbody", rows.map((r) => h("tr", r.map((v, i) => h("td", cols[i] && cols[i][1] ? { class: cols[i][1] } : null, v))))));
}

export const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
