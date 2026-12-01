// Grande carte au centre des exercices, avec retournement animé (port de CardWidget).
import { h } from "./dom.js";
import { paintCard } from "../draw/cards.js";
import { setupCanvas, font, NUM_FONT, roundRect } from "../draw/color.js";
import { COLORS } from "../logic/config.js";

export class CardView {
  constructor(width = 560, height = 320) {
    this.w = width;
    this.h = height;
    this.card = null;
    this.flip = 0;
    this.pile = 0;
    this.remaining = 0;
    this.canvas = h("canvas.card-big");
    this.el = h("div", { style: { display: "flex", justifyContent: "center", width: "100%" } }, this.canvas);
    this.ctx = setupCanvas(this.canvas, width, height);
    this.canvas.style.maxWidth = "100%";
    this.canvas.style.height = "auto";
    this.draw();
  }

  showCard(card, animate = true) {
    this.card = card;
    cancelAnimationFrame(this.raf);
    if (animate && card) {
      const t0 = performance.now();
      const step = (now) => {
        const t = Math.min(1, (now - t0) / 260);
        this.flip = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2;
        this.draw();
        if (t < 1) this.raf = requestAnimationFrame(step);
      };
      this.raf = requestAnimationFrame(step);
    } else {
      this.flip = card ? 1 : 0;
      this.draw();
    }
  }

  draw() {
    const ctx = this.ctx;
    ctx.clearRect(0, 0, this.w, this.h);
    const ch = Math.min(this.h - 20, 300);
    const cw = ch * 0.71;
    const cx = this.w / 2, cy = this.h / 2;
    const sw = cw * 0.6, sh = (cw * 0.6) / 0.71;
    for (let i = 0; i < Math.min(this.remaining, 10); i++) {
      paintCard(ctx, cx + cw * 0.75 + i * 1.6 + sw / 2, cy - i * 1.6, sw, sh, null, { flip: 0 });
    }
    for (let i = 0; i < Math.min(this.pile, 10); i++) {
      paintCard(ctx, cx - cw * 0.75 - sw / 2 - i * 1.6, cy - i * 1.6, sw, sh, null, { flip: 0 });
    }
    ctx.font = font(14, NUM_FONT, false);
    ctx.fillStyle = COLORS.text_dim;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    if (this.remaining) ctx.fillText(`${this.remaining} restantes`, cx + cw * 0.75 + sw / 2, cy + sh / 2 + 16);
    if (this.pile) ctx.fillText(`${this.pile} passées`, cx - cw * 0.75 - sw / 2, cy + sh / 2 + 16);
    if (!this.card) {
      ctx.save();
      ctx.setLineDash([8, 6]);
      ctx.strokeStyle = COLORS.gold_dark;
      ctx.lineWidth = 2;
      roundRect(ctx, cx - cw / 2, cy - ch / 2, cw, ch, 14);
      ctx.stroke();
      ctx.restore();
      return;
    }
    // flip 0 → 1 : la carte se retourne (dos puis face)
    paintCard(ctx, cx, cy, cw, ch, this.card, { flip: this.flip });
  }
}
