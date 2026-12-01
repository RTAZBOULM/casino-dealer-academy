// Annonce animée : montée de grade, promotion ou rétrogradation (file d'attente).
import { h } from "./dom.js";
import { badgeCanvas } from "../draw/badge.js";
import { COLORS } from "../logic/config.js";

export class PromotionOverlay {
  constructor(ctx) {
    this.ctx = ctx;
    this.queue = [];
    this.busy = false;
    this.el = h("div.overlay", { "aria-live": "polite", onclick: () => this._fadeOut(true) });
    document.body.append(this.el);
    ctx.on("grade_up", (g) => this.announce(g));
    ctx.on("rank_changed", (k, l) => this.announceRank(k, l));
  }

  announce(grade) {
    this.show(grade, "PROMOTION", "Félicitations, votre travail porte ses fruits.");
  }

  announceRank(kind, label) {
    const rank = this.ctx.rankedState().rank;
    if (kind === "promotion") this.show(label, "RANG SUPÉRIEUR", "Nouvelle division atteinte en classé.", rank, COLORS.gold);
    else if (kind === "retrogradation") this.show(label, "RÉTROGRADATION", "Reprenez la main : chaque partie compte.", rank, COLORS.orange);
    else this.show(label, "PLACEMENT TERMINÉ", "Votre rang classé de départ.", rank, COLORS.gold);
  }

  show(text, title, subtitle, rank = null, accent = COLORS.gold) {
    const item = { text, title, subtitle, rank, accent };
    if (this.busy) { this.queue.push(item); return; }
    this._display(item);
  }

  _display({ text, title, subtitle, rank, accent }) {
    this.busy = true;
    this.el.replaceChildren(h("div.card", { style: { borderColor: accent } },
      rank ? badgeCanvas(120, rank) : null,
      h("div.t1", { style: { color: rank ? accent : COLORS.text_dim } }, title),
      h("div.t2", { style: { color: COLORS.gold_light } }, text),
      h("div.t3", subtitle)));
    requestAnimationFrame(() => this.el.classList.add("show"));
    clearTimeout(this.t1);
    clearTimeout(this.t2);
    this.t1 = setTimeout(() => this._fadeOut(), 600 + 2800);
  }

  _fadeOut(now = false) {
    if (!this.busy) return;
    clearTimeout(this.t1);
    this.el.classList.remove("show");
    clearTimeout(this.t2);
    this.t2 = setTimeout(() => this._next(), now ? 300 : 650);
  }

  _next() {
    this.busy = false;
    if (this.queue.length) this._display(this.queue.shift());
  }
}
