// Sons synthétisés à la volée avec WebAudio (port de ui/sound.py), aucun fichier.
import { Rng } from "./rng.js";

const RATE = 44100;

function card(rng) {
  const n = Math.floor(RATE * 0.16);
  const out = new Float32Array(n);
  let prev = 0;
  for (let i = 0; i < n; i++) {
    const t = i / n;
    const env = t < 0.08 ? t / 0.08 : Math.exp(-(t - 0.08) * 9);
    prev = prev * 0.55 + (rng.random() * 2 - 1) * 0.45;
    out[i] = prev * env * 0.55;
  }
  return out;
}

function chip(rng) {
  const n = Math.floor(RATE * 0.12);
  const out = new Float32Array(n);
  for (const [start, f] of [[0, 3100], [Math.floor(RATE * 0.035), 2600]]) {
    for (let i = start; i < n; i++) {
      const t = (i - start) / RATE;
      out[i] += Math.sin(2 * Math.PI * f * t) * Math.exp(-t * 70) * 0.45;
      out[i] += (rng.random() * 2 - 1) * Math.exp(-t * 200) * 0.25;
    }
  }
  return out;
}

function tones(freqs, dur = 0.11, decay = 6.0, vol = 0.35) {
  const per = Math.floor(RATE * dur);
  const out = new Float32Array(per * freqs.length);
  freqs.forEach((f, k) => {
    for (let i = 0; i < per; i++) {
      const t = i / RATE;
      const env = Math.min(1, t * 200) * Math.exp(-t * decay);
      out[k * per + i] = (Math.sin(2 * Math.PI * f * t) + 0.3 * Math.sin(4 * Math.PI * f * t)) * env * vol;
    }
  });
  return out;
}

const BUILDERS = {
  card: (r) => card(r),
  chip: (r) => chip(r),
  ok: () => tones([880, 1320], 0.12),
  error: () => tones([220, 180], 0.16, 4, 0.3),
  levelup: () => tones([523, 659, 784, 1046], 0.13, 3.5),
  flip: (r) => card(r).slice(0, Math.floor(RATE * 0.08)),
};

export class SoundPlayer {
  constructor(enabled = true) {
    this.enabled = enabled;
    this.ctx = null;
    this.buffers = {};
  }

  _ensure() {
    if (this.ctx) return true;
    const AC = typeof window !== "undefined" && (window.AudioContext || window.webkitAudioContext);
    if (!AC) return false;
    try {
      this.ctx = new AC();
      this.gain = this.ctx.createGain();
      this.gain.gain.value = 0.55;
      this.gain.connect(this.ctx.destination);
      const rng = new Rng(42);
      for (const [name, build] of Object.entries(BUILDERS)) {
        const data = build(rng);
        const buf = this.ctx.createBuffer(1, data.length, RATE);
        buf.copyToChannel(data, 0);
        this.buffers[name] = buf;
      }
      return true;
    } catch (e) {
      this.ctx = null;
      return false;
    }
  }

  play(name) {
    if (!this.enabled || !this._ensure() || !this.buffers[name]) return;
    if (this.ctx.state === "suspended") this.ctx.resume();
    const src = this.ctx.createBufferSource();
    src.buffer = this.buffers[name];
    src.connect(this.gain);
    src.start();
  }
}
