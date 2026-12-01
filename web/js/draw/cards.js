// Dessin des cartes au canvas (port de ui/graphics.py).
import { COLORS } from "../logic/config.js";
import { TITLE_FONT, font, roundRect, rgba } from "./color.js";

const RED = "#C0262D";
const BLACK = "#15171A";
export const CARD_W = 74, CARD_H = 104;

function suitPath(suit) {
  const p = new Path2D();
  if (suit === "♦") {
    p.moveTo(0, -1); p.lineTo(0.74, 0); p.lineTo(0, 1); p.lineTo(-0.74, 0); p.closePath();
  } else if (suit === "♥") {
    p.moveTo(0, 0.95);
    p.bezierCurveTo(-0.55, 0.5, -1.0, 0.12, -1.0, -0.38);
    p.bezierCurveTo(-1.0, -0.88, -0.42, -1.08, 0, -0.58);
    p.bezierCurveTo(0.42, -1.08, 1.0, -0.88, 1.0, -0.38);
    p.bezierCurveTo(1.0, 0.12, 0.55, 0.5, 0, 0.95);
    p.closePath();
  } else if (suit === "♠") {
    p.moveTo(0, -1.0);
    p.bezierCurveTo(0.55, -0.45, 1.0, -0.12, 1.0, 0.3);
    p.bezierCurveTo(1.0, 0.72, 0.45, 0.85, 0.1, 0.5);
    p.bezierCurveTo(0.14, 0.76, 0.26, 0.9, 0.46, 1.0);
    p.lineTo(-0.46, 1.0);
    p.bezierCurveTo(-0.26, 0.9, -0.14, 0.76, -0.1, 0.5);
    p.bezierCurveTo(-0.45, 0.85, -1.0, 0.72, -1.0, 0.3);
    p.bezierCurveTo(-1.0, -0.12, -0.55, -0.45, 0, -1.0);
    p.closePath();
  } else {
    for (const [cx, cy] of [[0, -0.5], [-0.5, 0.12], [0.5, 0.12]]) {
      p.moveTo(cx + 0.44, cy);
      p.arc(cx, cy, 0.44, 0, Math.PI * 2);
    }
    p.moveTo(-0.1, 0.0);
    p.lineTo(0.1, 0.0);
    p.bezierCurveTo(0.12, 0.6, 0.25, 0.88, 0.45, 1.0);
    p.lineTo(-0.45, 1.0);
    p.bezierCurveTo(-0.25, 0.88, -0.12, 0.6, -0.1, 0.0);
    p.closePath();
    p.rect(-0.12, -0.1, 0.24, 0.5);
  }
  return p;
}

const SUIT_CACHE = {};

export function drawSuit(ctx, x, y, size, suit, color, flipped = false) {
  const path = (SUIT_CACHE[suit] ||= suitPath(suit));
  ctx.save();
  ctx.translate(x, y);
  if (flipped) ctx.rotate(Math.PI);
  ctx.scale(size / 2, size / 2);
  ctx.fillStyle = color;
  ctx.fill(path, "nonzero");
  ctx.restore();
}

const PIP_LAYOUT = {
  2: [[0.5, 0], [0.5, 1]],
  3: [[0.5, 0], [0.5, 0.5], [0.5, 1]],
  4: [[0, 0], [1, 0], [0, 1], [1, 1]],
  5: [[0, 0], [1, 0], [0.5, 0.5], [0, 1], [1, 1]],
  6: [[0, 0], [1, 0], [0, 0.5], [1, 0.5], [0, 1], [1, 1]],
  7: [[0, 0], [1, 0], [0.5, 0.25], [0, 0.5], [1, 0.5], [0, 1], [1, 1]],
  8: [[0, 0], [1, 0], [0.5, 0.25], [0, 0.5], [1, 0.5], [0.5, 0.75], [0, 1], [1, 1]],
  9: [[0, 0], [1, 0], [0, 1 / 3], [1, 1 / 3], [0.5, 0.5], [0, 2 / 3], [1, 2 / 3], [0, 1], [1, 1]],
  10: [[0, 0], [1, 0], [0.5, 1 / 6], [0, 1 / 3], [1, 1 / 3], [0, 2 / 3], [1, 2 / 3], [0.5, 5 / 6], [0, 1], [1, 1]],
};

function text(ctx, str, x, y, w, h, color, f) {
  ctx.fillStyle = color;
  ctx.font = f;
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText(str, x + w / 2, y + h / 2 + 1);
}

export function paintCardBack(ctx, x, y, w, h) {
  const rad = w * 0.08;
  roundRect(ctx, x, y, w, h, rad);
  ctx.fillStyle = "#F5F0E4";
  ctx.fill();
  ctx.lineWidth = Math.max(1, w * 0.02);
  ctx.strokeStyle = "#E9E2D0";
  ctx.stroke();
  const m = w * 0.07;
  const ix = x + m, iy = y + m, iw = w - 2 * m, ih = h - 2 * m;
  const g = ctx.createLinearGradient(ix, iy, ix + iw, iy + ih);
  g.addColorStop(0, "#7A1020");
  g.addColorStop(1, "#3E0710");
  roundRect(ctx, ix, iy, iw, ih, rad * 0.6);
  ctx.fillStyle = g;
  ctx.fill();
  ctx.save();
  roundRect(ctx, ix, iy, iw, ih, rad * 0.6);
  ctx.clip();
  ctx.strokeStyle = "rgba(212,175,55,0.43)";
  ctx.lineWidth = Math.max(0.6, w * 0.012);
  const step = w * 0.12;
  ctx.beginPath();
  for (let lx = ix - ih; lx < ix + iw + ih; lx += step) {
    ctx.moveTo(lx, iy); ctx.lineTo(lx + ih, iy + ih);
    ctx.moveTo(lx, iy + ih); ctx.lineTo(lx + ih, iy);
  }
  ctx.stroke();
  ctx.restore();
  const cx = ix + iw / 2, cy = iy + ih / 2, rr = w * 0.22;
  ctx.beginPath();
  ctx.arc(cx, cy, rr, 0, Math.PI * 2);
  ctx.fillStyle = "#2A0509";
  ctx.fill();
  ctx.strokeStyle = COLORS.gold;
  ctx.lineWidth = Math.max(1, w * 0.02);
  ctx.stroke();
  text(ctx, "CDA", cx - rr, cy - rr, 2 * rr, 2 * rr, COLORS.gold_light, font(w * 0.16, TITLE_FONT));
}

function paintIndex(ctx, x, y, w, h, card, color) {
  const bx = x + w * 0.02, by = y + h * 0.025, bw = w * 0.24, bh = h * 0.16;
  const label = card.label;
  ctx.save();
  if (label === "10" && "letterSpacing" in ctx) ctx.letterSpacing = `${-h * 0.02}px`;
  text(ctx, label, bx, by, bw, bh, color, font(h * 0.15, TITLE_FONT));
  ctx.restore();
  drawSuit(ctx, bx + bw / 2, by + bh + h * 0.065, h * 0.1, card.suit, color);
}

function paintFaceCard(ctx, x, y, w, h, card, color) {
  const g = ctx.createLinearGradient(x, y, x, y + h);
  g.addColorStop(0, "#FBF3DC");
  g.addColorStop(0.5, "#F3E3B5");
  g.addColorStop(1, "#FBF3DC");
  ctx.fillStyle = g;
  ctx.fillRect(x, y, w, h);
  ctx.strokeStyle = COLORS.gold_dark;
  ctx.lineWidth = Math.max(1, w * 0.03);
  ctx.strokeRect(x, y, w, h);
  ctx.strokeStyle = color;
  ctx.lineWidth = Math.max(0.8, w * 0.015);
  ctx.strokeRect(x + w * 0.07, y + w * 0.07, w - w * 0.14, h - w * 0.14);
  const cx = x + w / 2, cy = y + h / 2;
  ctx.beginPath();
  ctx.moveTo(x + w * 0.1, cy + h * 0.08);
  ctx.lineTo(x + w - w * 0.1, cy - h * 0.08);
  ctx.lineTo(x + w - w * 0.1, cy + h * 0.02);
  ctx.lineTo(x + w * 0.1, cy + h * 0.18);
  ctx.closePath();
  ctx.fillStyle = rgba("#1F4E9A", 60 / 255);
  ctx.fill();
  if (card.rank === 12 || card.rank === 13) {
    const cw = w * 0.42, ch = h * 0.12, top = y + h * 0.16;
    ctx.beginPath();
    ctx.moveTo(cx - cw / 2, top + ch);
    ctx.lineTo(cx - cw / 2, top);
    ctx.lineTo(cx - cw / 4, top + ch * 0.5);
    ctx.lineTo(cx, top - ch * 0.15);
    ctx.lineTo(cx + cw / 4, top + ch * 0.5);
    ctx.lineTo(cx + cw / 2, top);
    ctx.lineTo(cx + cw / 2, top + ch);
    ctx.closePath();
    ctx.fillStyle = COLORS.gold;
    ctx.fill();
    ctx.strokeStyle = COLORS.gold_dark;
    ctx.lineWidth = Math.max(0.8, w * 0.02);
    ctx.stroke();
  }
  text(ctx, card.label, x, cy - h * 0.24, w, h * 0.44, color, font(h * 0.36, TITLE_FONT));
  drawSuit(ctx, cx, y + h - h * 0.17, h * 0.16, card.suit, color);
}

export function paintCardFace(ctx, x, y, w, h, card) {
  const rad = w * 0.08;
  const g = ctx.createLinearGradient(x, y, x + w, y + h);
  g.addColorStop(0, "#FFFFFF");
  g.addColorStop(1, "#F1ECE0");
  roundRect(ctx, x, y, w, h, rad);
  ctx.fillStyle = g;
  ctx.fill();
  ctx.strokeStyle = "#C9C2B3";
  ctx.lineWidth = Math.max(1, w * 0.012);
  ctx.stroke();
  const color = card.isRed ? RED : BLACK;
  paintIndex(ctx, x, y, w, h, card, color);
  ctx.save();
  ctx.translate(x + w / 2, y + h / 2);
  ctx.rotate(Math.PI);
  ctx.translate(-(x + w / 2), -(y + h / 2));
  paintIndex(ctx, x, y, w, h, card, color);
  ctx.restore();

  const ix = x + w * 0.27, iy = y + h * 0.17, iw = w * 0.46, ih = h * 0.66;
  if (card.rank === 1) {
    drawSuit(ctx, ix + iw / 2, iy + ih / 2, h * 0.36, card.suit, color);
    return;
  }
  if (card.isFace) {
    paintFaceCard(ctx, ix - w * 0.03, iy - h * 0.03, iw + w * 0.06, ih + h * 0.06, card, color);
    return;
  }
  const pip = h * (card.rank < 9 ? 0.13 : 0.115);
  const ax = ix + pip * 0.3, ay = iy + pip * 0.45, aw = iw - pip * 0.6, ah = ih - pip * 0.9;
  for (const [fx, fy] of PIP_LAYOUT[card.rank]) {
    drawSuit(ctx, ax + fx * aw, ay + fy * ah, pip, card.suit, color, fy > 0.5);
  }
}

/** Carte centrée en (cx, cy). flip : 0 = dos, 1 = face (retournement animé). */
export function paintCard(ctx, cx, cy, w, h, card, { flip = 1, shadow = true, highlight = false, rotation = 0 } = {}) {
  const sx = Math.abs(Math.cos(Math.PI * flip));
  ctx.save();
  ctx.translate(cx, cy);
  if (rotation) ctx.rotate(rotation);
  if (shadow) {
    ctx.fillStyle = "rgba(0,0,0,0.31)";
    roundRect(ctx, (-w / 2) * sx + 3, -h / 2 + 5, w * sx, h, 6);
    ctx.fill();
  }
  ctx.save();
  ctx.scale(Math.max(sx, 0.02), 1);
  if (flip >= 0.5 && card) paintCardFace(ctx, -w / 2, -h / 2, w, h, card);
  else paintCardBack(ctx, -w / 2, -h / 2, w, h);
  ctx.restore();
  if (highlight) {
    roundRect(ctx, -w / 2 - 3, -h / 2 - 3, w + 6, h + 6, 8);
    ctx.strokeStyle = COLORS.orange;
    ctx.lineWidth = 3;
    ctx.stroke();
  }
  ctx.restore();
}
