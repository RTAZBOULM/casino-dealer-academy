// Tapis de paiement avec rack de 10 jetons (port de ChipTable) et piles à décompter.
import { h } from "./dom.js";
import { Scene, Item } from "./scene.js";
import { paintChip } from "../draw/chips.js";
import { CHIP_VALUES, CHIP_BY_VALUE, COLORS } from "../logic/config.js";
import { TITLE_FONT, NUM_FONT, font, roundRect, lighter, darker, setupCanvas } from "../draw/color.js";

/** Jeton posé (clic : le reprendre). */
export function chipItem(value, r = 26, props = {}) {
  const it = new Item({ value, r, ...props });
  it.draw = (ctx) => paintChip(ctx, it.x, it.y, it.r, CHIP_BY_VALUE[it.value], { highlight: it.hover && !!it.onClick });
  return it;
}

/** Colonne de jetons du rack : clic = prendre, glisser = déposer. */
export function rackChip(value, r = 30, depth = 4, props = {}) {
  const it = new Item({ value, r, depth, ...props });
  it.draw = (ctx) => {
    if (it.disabled) ctx.globalAlpha *= 0.45;
    for (let i = 0; i < it.depth; i++) {
      paintChip(ctx, it.x, it.y - i * it.r * 0.16, it.r, CHIP_BY_VALUE[it.value],
        { highlight: it.hover && !it.disabled && i === it.depth - 1, shadow: i === 0 });
    }
  };
  it.hit = (px, py) => Math.abs(px - it.x) <= it.r + 2 && py <= it.y + it.r + 2 && py >= it.y - it.r - it.depth * it.r * 0.16 - 2;
  it.makeGhost = () => chipItem(it.value, it.r);
  return it;
}

export class ChipTable {
  static W = 980;
  static H = 430;

  constructor(sound = null, onChange = null) {
    this.sound = sound;
    this.onChange = onChange;
    this.enabled = true;
    this.placed = [];
    this.zone = { x: 250, y: 30, w: 480, h: 210 };
    this.scene = new Scene(ChipTable.W, ChipTable.H, (ctx) => this.background(ctx));
    this.rack = CHIP_VALUES.map((v, i) => this.scene.add(rackChip(v, 30, 4, {
      x: 65 + i * 94, y: 352, z: 5,
      onClick: () => this.addChip(v),
      onDrop: (x, y) => this.dropped(v, x, y),
    })));
    this.el = h("div.chip-table", this.scene.canvas);
  }

  background(ctx) {
    const { W, H } = ChipTable;
    const g = ctx.createRadialGradient(W / 2, H * 0.35, 0, W / 2, H * 0.35, W * 0.65);
    g.addColorStop(0, "#13734A");
    g.addColorStop(1, COLORS.felt_dark);
    roundRect(ctx, 4, 4, W - 8, H - 8, 26);
    ctx.fillStyle = g;
    ctx.fill();
    ctx.lineWidth = 3;
    ctx.strokeStyle = COLORS.gold_dark;
    ctx.stroke();
    const z = this.zone;
    ctx.save();
    ctx.setLineDash([8, 6]);
    roundRect(ctx, z.x, z.y, z.w, z.h, 20);
    ctx.fillStyle = "rgba(0,0,0,0.16)";
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = COLORS.felt_line;
    ctx.stroke();
    ctx.restore();
    ctx.font = font(16, TITLE_FONT, false);
    ctx.fillStyle = "rgba(232,210,138,0.6)";
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    if ("letterSpacing" in ctx) ctx.letterSpacing = "3px";
    ctx.fillText("ZONE DE PAIEMENT", z.x + z.w / 2, z.y + z.h - 18);
    if ("letterSpacing" in ctx) ctx.letterSpacing = "0px";
    const rg = ctx.createLinearGradient(0, 300, 0, 410);
    rg.addColorStop(0, "#2B1D12");
    rg.addColorStop(1, "#120B06");
    roundRect(ctx, 18, 300, W - 36, 110, 14);
    ctx.fillStyle = rg;
    ctx.fill();
    ctx.lineWidth = 2;
    ctx.strokeStyle = COLORS.gold_dark;
    ctx.stroke();
  }

  relayout(animate = true) {
    const groups = new Map();
    for (const c of this.placed) {
      if (!groups.has(c.value)) groups.set(c.value, []);
      groups.get(c.value).push(c);
    }
    const values = [...groups.keys()].sort((a, b) => b - a);
    const cols = Math.max(1, values.length);
    const step = Math.min(70, (this.zone.w - 40) / cols);
    const x0 = this.zone.x + this.zone.w / 2 - (step * (cols - 1)) / 2;
    values.forEach((v, col) => {
      groups.get(v).forEach((chip, k) => {
        const x = x0 + col * step, y = this.zone.y + 130 - k * 7;
        chip.z = 10 + k;
        if (animate) this.scene.animate(chip, { x, y }, 180);
        else { chip.x = x; chip.y = y; }
      });
    });
    this.scene.invalidate();
  }

  addChip(value) {
    if (!this.enabled) return;
    const rack = this.rack.find((r) => r.value === value);
    const chip = chipItem(value, 26, { x: rack.x, y: rack.y, onClick: (c) => this.removeChip(c) });
    this.scene.add(chip);
    this.placed.push(chip);
    this.relayout();
    if (this.sound) this.sound.play("chip");
    if (this.onChange) this.onChange(this.total());
  }

  dropped(value, x, y) {
    const z = this.zone;
    if (x >= z.x - 30 && x <= z.x + z.w + 30 && y >= z.y - 30 && y <= z.y + z.h + 30) this.addChip(value);
  }

  removeChip(chip) {
    if (!this.enabled || !this.placed.includes(chip)) return;
    this.placed = this.placed.filter((c) => c !== chip);
    this.scene.remove(chip);
    this.relayout();
    if (this.onChange) this.onChange(this.total());
  }

  clear() {
    for (const c of this.placed) this.scene.remove(c);
    this.placed = [];
    if (this.onChange) this.onChange(0);
  }

  setChips(values) {
    this.clear();
    for (const v of values) {
      const chip = chipItem(v, 26, { onClick: (c) => this.removeChip(c) });
      this.scene.add(chip);
      this.placed.push(chip);
    }
    this.relayout(false);
    if (this.onChange) this.onChange(this.total());
  }

  values() { return this.placed.map((c) => c.value); }
  total() { return this.values().reduce((a, b) => a + b, 0); }

  setInteractive(on) {
    this.enabled = on;
    for (const r of this.rack) r.disabled = !on;
    for (const c of this.placed) c.disabled = !on;
    this.scene.invalidate();
  }
}

/** Piles de jetons vues de côté, une par valeur (mode décomposition et examen). */
export function paintChipPiles(canvas, values, w = 560, hgt = 280) {
  const ctx = setupCanvas(canvas, w, hgt);
  ctx.clearRect(0, 0, w, hgt);
  const g = ctx.createRadialGradient(w / 2, hgt / 2, 0, w / 2, hgt / 2, w * 0.7);
  g.addColorStop(0, COLORS.felt);
  g.addColorStop(1, COLORS.felt_dark);
  roundRect(ctx, 4, 4, w - 8, hgt - 8, 18);
  ctx.fillStyle = g;
  ctx.fill();
  ctx.lineWidth = 2;
  ctx.strokeStyle = COLORS.gold_dark;
  ctx.stroke();
  if (!values.length) return;
  const groups = new Map();
  for (const v of values) groups.set(v, (groups.get(v) || 0) + 1);
  const vals = [...groups.keys()].sort((a, b) => b - a);
  const rad = Math.min(46, (w - 8) / (vals.length * 3));
  const thick = rad * 0.42;
  const gap = rad * 2.7;
  const x0 = w / 2 - ((vals.length - 1) * gap) / 2;
  const baseY = hgt / 2 + (Math.max(...groups.values()) * thick) / 2 + rad * 0.3;
  vals.forEach((v, i) => {
    const spec = CHIP_BY_VALUE[v];
    const x = x0 + i * gap;
    const n = groups.get(v);
    ctx.beginPath();
    ctx.ellipse(x + rad * 0.1, baseY - thick * 0.2, rad * 1.05, rad * 0.36, 0, 0, Math.PI * 2);
    ctx.fillStyle = "rgba(0,0,0,0.35)";
    ctx.fill();
    for (let k = 0; k < n; k++) paintSlice(ctx, x, baseY - k * thick, rad, thick, spec);
    const topY = baseY - n * thick;
    ctx.save();
    ctx.translate(x, topY);
    ctx.scale(1, 0.38);
    paintChip(ctx, 0, 0, rad, spec, { shadow: false });
    ctx.restore();
    ctx.font = font(rad * 0.5, NUM_FONT);
    ctx.fillStyle = COLORS.gold_light;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(spec.label + " €", x, topY - rad * 0.75);
  });
}

function paintSlice(ctx, x, bottom, rad, thick, spec) {
  const g = ctx.createLinearGradient(x - rad, 0, x + rad, 0);
  g.addColorStop(0, darker(spec.color, 150));
  g.addColorStop(0.35, lighter(spec.color, 120));
  g.addColorStop(1, darker(spec.color, 170));
  ctx.beginPath();
  ctx.ellipse(x, bottom, rad, rad * 0.38, 0, 0, Math.PI);
  ctx.lineTo(x - rad, bottom - thick);
  ctx.ellipse(x, bottom - thick, rad, rad * 0.38, 0, Math.PI, 0, true);
  ctx.closePath();
  ctx.fillStyle = g;
  ctx.fill();
  ctx.lineWidth = 0.8;
  ctx.strokeStyle = darker(spec.color, 200);
  ctx.stroke();
  ctx.fillStyle = spec.accent;
  for (const f of [-0.75, -0.3, 0.15, 0.6]) {
    ctx.fillRect(x + f * rad, bottom - thick * 0.75 + rad * 0.2, rad * 0.18, thick * 0.6);
  }
}
