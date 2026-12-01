// Dessin des jetons au canvas (port de paint_chip / paint_chip_stack).
import { CHIP_BY_VALUE, COLORS } from "../logic/config.js";
import { NUM_FONT, font, lighter, darker, roundRect } from "./color.js";

export function paintChip(ctx, cx, cy, r, spec, { highlight = false, shadow = true } = {}) {
  if (typeof spec === "number") spec = CHIP_BY_VALUE[spec];
  const base = spec.color;
  if (shadow) {
    ctx.beginPath();
    ctx.arc(cx + r * 0.07, cy + r * 0.12, r, 0, Math.PI * 2);
    ctx.fillStyle = "rgba(0,0,0,0.37)";
    ctx.fill();
  }
  const gx = cx - r * 0.35, gy = cy - r * 0.35;
  const g = ctx.createRadialGradient(gx, gy, 0, gx, gy, r * 1.6);
  g.addColorStop(0, lighter(base, 135));
  g.addColorStop(1, darker(base, 135));
  ctx.beginPath();
  ctx.arc(cx, cy, r, 0, Math.PI * 2);
  ctx.fillStyle = g;
  ctx.fill();
  ctx.lineWidth = Math.max(0.8, r * 0.05);
  ctx.strokeStyle = darker(base, 170);
  ctx.stroke();
  ctx.fillStyle = spec.accent;
  for (let i = 0; i < 8; i++) {
    ctx.save();
    ctx.translate(cx, cy);
    ctx.rotate(((i * 45 + 22.5) * Math.PI) / 180);
    roundRect(ctx, -r * 0.13, -r * 0.97, r * 0.26, r * 0.25, r * 0.05);
    ctx.fill();
    ctx.restore();
  }
  ctx.save();
  ctx.setLineDash([r * 0.2, r * 0.1]);
  ctx.lineWidth = Math.max(0.6, r * 0.05);
  ctx.strokeStyle = spec.accent;
  ctx.beginPath();
  ctx.arc(cx, cy, r * 0.69, 0, Math.PI * 2);
  ctx.stroke();
  ctx.restore();
  const ix = cx - r * 0.2, iy = cy - r * 0.2;
  const ig = ctx.createRadialGradient(ix, iy, 0, ix, iy, r * 0.8);
  ig.addColorStop(0, lighter(base, 125));
  ig.addColorStop(1, base);
  ctx.beginPath();
  ctx.arc(cx, cy, r * 0.56, 0, Math.PI * 2);
  ctx.fillStyle = ig;
  ctx.fill();
  ctx.lineWidth = Math.max(0.6, r * 0.03);
  ctx.strokeStyle = darker(base, 150);
  ctx.stroke();
  ctx.fillStyle = spec.text;
  ctx.font = font(r * (spec.label.length <= 2 ? 0.55 : 0.4), NUM_FONT);
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(spec.label, cx, cy + r * 0.03);
  if (highlight) {
    ctx.beginPath();
    ctx.arc(cx, cy, r * 1.06, 0, Math.PI * 2);
    ctx.lineWidth = Math.max(1.5, r * 0.09);
    ctx.strokeStyle = COLORS.gold_light;
    ctx.stroke();
  }
}

/** Pile vue de dessus en légère perspective, le plus gros jeton en bas. */
export function paintChipStack(ctx, x, y, r, values, dy = null) {
  dy = dy === null ? r * 0.2 : dy;
  [...values].sort((a, b) => b - a).forEach((v, i) => {
    paintChip(ctx, x, y - i * dy, r, CHIP_BY_VALUE[v], { shadow: i === 0 });
  });
}

/** Pile vue de côté (tranches), pour le mode décomposition. */
export function paintChipPileSide(ctx, x, yBottom, w, values) {
  const h = Math.max(6, w * 0.16);
  [...values].sort((a, b) => b - a).forEach((v, i) => {
    const spec = CHIP_BY_VALUE[v];
    const y = yBottom - (i + 1) * h;
    const g = ctx.createLinearGradient(x - w / 2, 0, x + w / 2, 0);
    g.addColorStop(0, darker(spec.color, 130));
    g.addColorStop(0.45, lighter(spec.color, 125));
    g.addColorStop(1, darker(spec.color, 150));
    roundRect(ctx, x - w / 2, y, w, h - 1, h * 0.35);
    ctx.fillStyle = g;
    ctx.fill();
    ctx.lineWidth = 1;
    ctx.strokeStyle = darker(spec.color, 190);
    ctx.stroke();
    ctx.fillStyle = spec.accent;
    for (let k = 0; k < 5; k++) {
      const sx = x - w / 2 + w * (0.08 + k * 0.2);
      ctx.fillRect(sx, y + h * 0.18, w * 0.06, h * 0.6);
    }
  });
}
