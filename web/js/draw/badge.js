// Insigne de rang classé : plaque hexagonale (port de ui/rank_badge.py).
import { drawSuit } from "./cards.js";
import { NUM_FONT, font, lighter, darker, rgba, roundRect, setupCanvas } from "./color.js";
import { CHAMPION, CHAMPION_RP, TIER_RP, TIERS, rankFor } from "../logic/ranked.js";

const UNRANKED_COLOR = "#6E7873";
const TIER_SUITS = ["♣", "♣", "♦", "♦", "♥", "♥", "♠", "♠"];
const rad = (d) => (d * Math.PI) / 180;

function hexagon(ctx, cx, cy, r) {
  ctx.beginPath();
  for (let i = 0; i < 6; i++) {
    const a = rad(60 * i - 90);
    const x = cx + r * Math.cos(a), y = cy + r * Math.sin(a);
    if (i === 0) ctx.moveTo(x, y); else ctx.lineTo(x, y);
  }
  ctx.closePath();
}

function wings(ctx, cx, cy, r, color, count) {
  ctx.fillStyle = color;
  for (const side of [-1, 1]) {
    for (let i = 0; i < count; i++) {
      const a = side < 0 ? rad(200 - i * 22) : rad(-20 + i * 22);
      const x = cx + Math.cos(a) * r * 1.02;
      const y = cy - Math.sin(a) * r * 0.95 + r * 0.25;
      ctx.save();
      ctx.translate(x, y);
      ctx.rotate(rad(-(a * 180) / Math.PI + (side < 0 ? 90 : -90)));
      ctx.beginPath();
      ctx.moveTo(0, -r * 0.16);
      ctx.quadraticCurveTo(r * 0.09, 0, 0, r * 0.16);
      ctx.quadraticCurveTo(-r * 0.09, 0, 0, -r * 0.16);
      ctx.fill();
      ctx.restore();
    }
  }
}

function crown(ctx, cx, cy, w, color) {
  const h = w * 0.55;
  const x0 = cx - w / 2, y0 = cy + h / 2;
  ctx.beginPath();
  ctx.moveTo(x0, y0);
  ctx.lineTo(x0, y0 - h * 0.55);
  ctx.lineTo(x0 + w * 0.25, y0 - h * 0.2);
  ctx.lineTo(cx, y0 - h);
  ctx.lineTo(x0 + w * 0.75, y0 - h * 0.2);
  ctx.lineTo(x0 + w, y0 - h * 0.55);
  ctx.lineTo(x0 + w, y0);
  ctx.closePath();
  ctx.fillStyle = color;
  ctx.fill();
  ctx.lineWidth = Math.max(1, w * 0.04);
  ctx.strokeStyle = darker(color, 160);
  ctx.stroke();
}

/** Insigne dans le carré (x, y, side). rank = null : non classé. */
export function paintRankBadge(ctx, x, y, side, rank, showDivision = true) {
  ctx.save();
  const cx = x + side / 2, cy = y + side / 2;
  const r = side * 0.4;
  const base = rank ? rank.color : UNRANKED_COLOR;
  const light = lighter(base, 150), dark = darker(base, 230);
  const tier = rank ? rank.tier : -1;

  const halo = ctx.createRadialGradient(cx, cy, 0, cx, cy, r * 1.35);
  halo.addColorStop(0, rgba(base, (tier >= 3 ? 90 : 50) / 255));
  halo.addColorStop(1, "rgba(0,0,0,0)");
  ctx.beginPath();
  ctx.arc(cx, cy, r * 1.35, 0, Math.PI * 2);
  ctx.fillStyle = halo;
  ctx.fill();

  if (tier >= 3) wings(ctx, cx, cy, r, darker(base, 120), tier < 6 ? 3 : 4);

  hexagon(ctx, cx, cy, r);
  const g = ctx.createLinearGradient(cx, cy - r, cx, cy + r);
  g.addColorStop(0, light);
  g.addColorStop(0.5, base);
  g.addColorStop(1, dark);
  ctx.fillStyle = g;
  ctx.fill();
  ctx.lineWidth = Math.max(1, side * 0.012);
  ctx.strokeStyle = "rgba(0,0,0,0.63)";
  ctx.stroke();

  ctx.fillStyle = "rgba(255,255,255,0.67)";
  for (let i = 0; i < 6; i++) {
    const a = rad(60 * i - 60);
    ctx.save();
    ctx.translate(cx + r * 0.87 * Math.cos(a), cy + r * 0.87 * Math.sin(a));
    ctx.rotate(rad(60 * i + 30));
    roundRect(ctx, -r * 0.13, -r * 0.035, r * 0.26, r * 0.07, 2);
    ctx.fill();
    ctx.restore();
  }

  hexagon(ctx, cx, cy, r * 0.72);
  const gi = ctx.createLinearGradient(cx, cy - r, cx, cy + r);
  gi.addColorStop(0, "#202A26");
  gi.addColorStop(1, "#0B0F0D");
  ctx.fillStyle = gi;
  ctx.fill();
  ctx.lineWidth = Math.max(1, side * 0.014);
  ctx.strokeStyle = light;
  ctx.stroke();

  if (!rank) {
    ctx.fillStyle = light;
    ctx.font = font(r * 0.75, NUM_FONT);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText("?", cx, cy + r * 0.03);
  } else if (tier >= 7) {
    crown(ctx, cx, cy - r * 0.16, r * 0.62, "#F5D36B");
    drawSuit(ctx, cx, cy + r * 0.22, r * 0.32, "♠", light);
  } else {
    const dy = showDivision ? -r * 0.1 : 0;
    drawSuit(ctx, cx, cy + dy, r * 0.62, TIER_SUITS[tier], light);
  }

  if (rank && showDivision && rank.division !== null) {
    const rw = r * 0.95, rh = r * 0.36;
    const rx = cx - rw / 2, ry = cy + r * 0.42;
    const gr = ctx.createLinearGradient(rx, ry, rx, ry + rh);
    gr.addColorStop(0, light);
    gr.addColorStop(1, darker(base, 140));
    roundRect(ctx, rx, ry, rw, rh, rh * 0.25);
    ctx.fillStyle = gr;
    ctx.fill();
    ctx.lineWidth = Math.max(1, side * 0.01);
    ctx.strokeStyle = "rgba(0,0,0,0.7)";
    ctx.stroke();
    ctx.fillStyle = "#111";
    ctx.font = font(rh * 0.78, NUM_FONT);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(rank.roman, cx, ry + rh / 2 + 1);
  }
  ctx.restore();
}

/** Crée (ou redessine) un canvas carré contenant l'insigne. */
export function badgeCanvas(size, rank, canvas = null, showDivision = true) {
  canvas = canvas || document.createElement("canvas");
  canvas.classList.add("badge");
  const ctx = setupCanvas(canvas, size, size);
  ctx.clearRect(0, 0, size, size);
  paintRankBadge(ctx, 0, 0, size, rank, showDivision);
  return canvas;
}

/** Échelle des 8 rangs, dessinée dans un canvas de largeur w. */
export function paintLadder(canvas, w, current, h = 120) {
  const ctx = setupCanvas(canvas, w, h);
  ctx.clearRect(0, 0, w, h);
  const names = [...TIERS.map(([n]) => n), CHAMPION[0]];
  const n = names.length;
  const cw = w / n;
  const size = Math.min(cw * 0.86, h - 30);
  names.forEach((name, i) => {
    const cx = cw * i + cw / 2;
    const rp = i === n - 1 ? CHAMPION_RP : i * TIER_RP;
    ctx.globalAlpha = i <= current ? 1 : 0.32;
    if (i === current) {
      roundRect(ctx, cw * i + 3, 0, cw - 6, h, 10);
      ctx.fillStyle = "rgba(255,215,100,0.11)";
      ctx.fill();
      ctx.lineWidth = 2;
      ctx.strokeStyle = "#F5D36B";
      ctx.stroke();
    }
    paintRankBadge(ctx, cx - size / 2, 2, size, rankFor(rp), false);
    ctx.font = font(12, NUM_FONT, i === current);
    ctx.fillStyle = i === current ? "#F3E7C4" : "#B9C2BD";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(name, cx, size + 16);
  });
  ctx.globalAlpha = 1;
}
