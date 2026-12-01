// Petite scène 2D animée sur canvas : éléments, interpolations, clic et glisser.
// Coordonnées logiques fixes (W × H), mises à l'échelle à la largeur affichée.

const EASE = {
  linear: (t) => t,
  outCubic: (t) => 1 - Math.pow(1 - t, 3),
  inOutQuad: (t) => (t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2),
};

export class Item {
  constructor(props = {}) {
    this.x = 0; this.y = 0; this.rot = 0; this.flip = 1; this.alpha = 1; this.z = 0;
    this.visible = true;
    this.hover = false;
    Object.assign(this, props);
  }
  draw() {}
  /** Rectangle ou cercle de clic, en coordonnées de scène. */
  hit(px, py) {
    if (this.r) return (px - this.x) ** 2 + (py - this.y) ** 2 <= (this.r + 2) ** 2;
    if (this.w && this.h) return Math.abs(px - this.x) <= this.w / 2 && Math.abs(py - this.y) <= this.h / 2;
    return false;
  }
}

export class Scene {
  constructor(W, H, background = null, origin = null) {
    this.W = W;
    this.H = H;
    // Origine de la partie visible (permet de recadrer une scène plus grande).
    this.ox = origin ? origin.x : 0;
    this.oy = origin ? origin.y : 0;
    this.background = background;
    this.items = [];
    this.anims = new Set();
    this.overlays = []; // fonctions de dessin par-dessus les éléments
    this.canvas = document.createElement("canvas");
    this.canvas.style.width = "100%";
    this.canvas.style.aspectRatio = `${W} / ${H}`;
    this.canvas.style.touchAction = "none";
    this.ctx = this.canvas.getContext("2d");
    this.scale = 1;
    this.dirty = true;
    this.speed = 1;
    this.ghost = null;
    this._resize();
    this.ro = new ResizeObserver(() => this._resize());
    this.ro.observe(this.canvas);
    this._bindPointer();
    this._loop = this._loop.bind(this);
    this.raf = requestAnimationFrame(this._loop);
  }

  _resize() {
    const cssW = this.canvas.clientWidth || this.W;
    const dpr = Math.min(2.5, window.devicePixelRatio || 1);
    const bw = Math.max(1, Math.round(cssW * dpr));
    const bh = Math.max(1, Math.round((bw * this.H) / this.W));
    if (this.canvas.width !== bw || this.canvas.height !== bh) {
      this.canvas.width = bw;
      this.canvas.height = bh;
    }
    this.scale = bw / this.W;
    this.cssScale = cssW / this.W;
    this.dirty = true;
  }

  add(item) { this.items.push(item); this.dirty = true; return item; }
  remove(item) {
    this.items = this.items.filter((i) => i !== item);
    for (const a of [...this.anims]) if (a.item === item) { this.anims.delete(a); a.resolve(); }
    this.dirty = true;
  }
  clearItems(pred = () => true) {
    for (const it of this.items.filter(pred)) this.remove(it);
  }
  invalidate() { this.dirty = true; }

  /** Anime les propriétés numériques d'un élément ; renvoie une promesse. */
  animate(item, props, ms = 300, ease = "outCubic") {
    for (const a of [...this.anims]) {
      if (a.item === item && Object.keys(props).some((k) => k in a.to)) { this.anims.delete(a); a.resolve(); }
    }
    ms = Math.max(40, ms * this.speed);
    return new Promise((resolve) => {
      const from = {};
      for (const k of Object.keys(props)) from[k] = item[k];
      this.anims.add({ item, from, to: props, t0: performance.now(), ms, ease: EASE[ease] || EASE.outCubic, resolve });
      this.dirty = true;
    });
  }

  wait(ms) { return new Promise((r) => setTimeout(r, Math.max(20, ms * this.speed))); }

  _loop(now) {
    if (this.anims.size) {
      for (const a of [...this.anims]) {
        const t = Math.min(1, (now - a.t0) / a.ms);
        const e = a.ease(t);
        for (const k of Object.keys(a.to)) a.item[k] = a.from[k] + (a.to[k] - a.from[k]) * e;
        if (t >= 1) { this.anims.delete(a); a.resolve(); }
      }
      this.dirty = true;
    }
    if (this.dirty) this.render();
    this.raf = requestAnimationFrame(this._loop);
  }

  render() {
    this.dirty = false;
    const ctx = this.ctx;
    ctx.setTransform(1, 0, 0, 1, 0, 0);
    ctx.clearRect(0, 0, this.canvas.width, this.canvas.height);
    ctx.setTransform(this.scale, 0, 0, this.scale, -this.ox * this.scale, -this.oy * this.scale);
    if (this.background) this.background(ctx);
    const sorted = this.items.filter((i) => i.visible).sort((a, b) => a.z - b.z);
    for (const it of sorted) {
      ctx.save();
      ctx.globalAlpha = it.alpha;
      it.draw(ctx);
      ctx.restore();
    }
    for (const f of this.overlays) { ctx.save(); f(ctx); ctx.restore(); }
    if (this.ghost) {
      ctx.save();
      ctx.globalAlpha = 0.85;
      this.ghost.draw(ctx);
      ctx.restore();
    }
  }

  toScene(e) {
    const rect = this.canvas.getBoundingClientRect();
    return [this.ox + ((e.clientX - rect.left) / rect.width) * this.W, this.oy + ((e.clientY - rect.top) / rect.height) * this.H];
  }

  itemAt(x, y, pred = (it) => it.onClick || it.onDrop) {
    const sorted = this.items.filter((i) => i.visible && pred(i)).sort((a, b) => b.z - a.z);
    return sorted.find((it) => it.hit(x, y)) || null;
  }

  _bindPointer() {
    const c = this.canvas;
    let press = null;
    c.addEventListener("pointermove", (e) => {
      const [x, y] = this.toScene(e);
      if (press) {
        const dist = Math.hypot(x - press.x, y - press.y);
        if (press.item.onDrop && dist > 8 && !this.ghost) {
          this.ghost = press.item.makeGhost ? press.item.makeGhost() : null;
          if (this.ghost) c.setPointerCapture(e.pointerId);
        }
        if (this.ghost) { this.ghost.x = x; this.ghost.y = y; this.dirty = true; }
        return;
      }
      const it = this.itemAt(x, y);
      for (const i of this.items) {
        const hv = i === it && !i.disabled;
        if (i.hover !== hv) { i.hover = hv; this.dirty = true; }
      }
      c.style.cursor = it && !it.disabled ? (it.onDrop ? "grab" : "pointer") : "default";
    });
    c.addEventListener("pointerleave", () => {
      if (press) return;
      for (const i of this.items) if (i.hover) { i.hover = false; this.dirty = true; }
    });
    c.addEventListener("pointerdown", (e) => {
      const [x, y] = this.toScene(e);
      const it = this.itemAt(x, y);
      if (!it || it.disabled) return;
      e.preventDefault();
      press = { item: it, x, y };
    });
    const end = (e) => {
      if (!press) return;
      const [x, y] = this.toScene(e);
      const it = press.item;
      if (this.ghost) {
        this.ghost = null;
        this.dirty = true;
        if (it.onDrop) it.onDrop(x, y);
      } else if (it.onClick && it.hit(x, y)) {
        it.onClick(it);
      }
      press = null;
    };
    c.addEventListener("pointerup", end);
    c.addEventListener("pointercancel", () => { press = null; this.ghost = null; this.dirty = true; });
  }

  destroy() {
    cancelAnimationFrame(this.raf);
    this.ro.disconnect();
  }
}
