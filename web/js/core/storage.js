// Sauvegarde dans le navigateur (localStorage), même API que database.py.
import { DEFAULT_RULES, DEFAULT_SETTINGS } from "../logic/config.js";
import { isoDate } from "../logic/progression.js";

const KEY = "casino-dealer-academy.v1";

class MemoryStore {
  constructor() { this.m = new Map(); }
  getItem(k) { return this.m.has(k) ? this.m.get(k) : null; }
  setItem(k, v) { this.m.set(k, String(v)); }
  removeItem(k) { this.m.delete(k); }
}

function pickStore() {
  try {
    if (typeof localStorage !== "undefined") {
      const t = "__cda_test__";
      localStorage.setItem(t, "1");
      localStorage.removeItem(t);
      return localStorage;
    }
  } catch (e) { /* navigation privée, stockage bloqué */ }
  return new MemoryStore();
}

export function nowIso(d = new Date()) {
  const p = (x) => String(x).padStart(2, "0");
  return `${isoDate(d)}T${p(d.getHours())}:${p(d.getMinutes())}:${p(d.getSeconds())}`;
}

export class Database {
  constructor(store = null, key = KEY) {
    this.store = store || pickStore();
    this.key = key;
    this.persistent = !(this.store instanceof MemoryStore);
    this._load();
  }

  _load() {
    let data = null;
    try { data = JSON.parse(this.store.getItem(this.key) || "null"); } catch (e) { data = null; }
    this.data = data && Array.isArray(data.attempts)
      ? { attempts: data.attempts, kv: data.kv || {}, nextId: data.nextId || data.attempts.length + 1 }
      : { attempts: [], kv: {}, nextId: 1 };
  }

  _save() {
    try { this.store.setItem(this.key, JSON.stringify(this.data)); } catch (e) { /* quota */ }
  }

  addAttempt({ module, exercise = "", level = 1, duration = 0, correct = 0, errors = 0,
    success = false, xp = 0, details = {}, created_at = null }) {
    const id = this.data.nextId++;
    this.data.attempts.push({
      id, created_at: created_at || nowIso(), module, exercise, level: Math.trunc(level),
      duration: Number(duration), correct: Math.trunc(correct), errors: Math.trunc(errors),
      success: !!success, xp: Math.trunc(xp), details: JSON.parse(JSON.stringify(details || {})),
    });
    this._save();
    return id;
  }

  attempts({ module = null, exercise = null, limit = null, newestFirst = true } = {}) {
    let rows = this.data.attempts.filter((a) =>
      (!module || a.module === module) && (!exercise || a.exercise === exercise));
    rows = rows.slice().sort((a, b) => (newestFirst ? b.id - a.id : a.id - b.id));
    if (limit) rows = rows.slice(0, limit);
    return rows.map((r) => ({ ...r, details: { ...r.details } }));
  }

  totalXp() {
    return this.data.attempts.reduce((a, r) => a + r.xp, 0);
  }

  summary() {
    const rows = this.data.attempts;
    const correct = rows.reduce((a, r) => a + r.correct, 0);
    const errors = rows.reduce((a, r) => a + r.errors, 0);
    const answers = correct + errors;
    const minDur = (pred) => {
      const d = rows.filter(pred).map((r) => r.duration);
      return d.length ? Math.min(...d) : null;
    };
    let best = minDur((r) => r.module === "cards" && r.success && r.exercise === "ex3");
    if (best === null) best = minDur((r) => r.module === "cards" && r.success);
    return {
      attempts: rows.length,
      successes: rows.filter((r) => r.success).length,
      rate: answers ? (correct / answers) * 100 : 0,
      best_time: best,
      xp: this.totalXp(),
    };
  }

  practiceDays() {
    return [...new Set(this.data.attempts.map((r) => r.created_at.slice(0, 10)))].sort();
  }

  reset() {
    this.data.attempts = [];
    delete this.data.kv.ranked;
    this._save();
  }

  get(key, dflt = null) {
    return key in this.data.kv ? JSON.parse(JSON.stringify(this.data.kv[key])) : dflt;
  }

  set(key, value) {
    this.data.kv[key] = JSON.parse(JSON.stringify(value));
    this._save();
  }

  rules() { return { ...DEFAULT_RULES, ...(this.get("rules", {}) || {}) }; }
  settings() { return { ...DEFAULT_SETTINGS, ...(this.get("settings", {}) || {}) }; }

  /** Sauvegarde complète en texte JSON (export). */
  exportJson() {
    return JSON.stringify({ app: "casino-dealer-academy", version: 1, ...this.data }, null, 1);
  }

  /** Remplace la sauvegarde par un export. Lève une erreur si le fichier est invalide. */
  importJson(text) {
    const d = JSON.parse(text);
    if (!d || d.app !== "casino-dealer-academy" || !Array.isArray(d.attempts)) {
      throw new Error("Ce fichier n'est pas une sauvegarde Casino Dealer Academy.");
    }
    const maxId = d.attempts.reduce((a, r) => Math.max(a, r.id || 0), 0);
    this.data = { attempts: d.attempts, kv: d.kv || {}, nextId: Math.max(d.nextId || 0, maxId + 1) };
    this._save();
  }
}

export { MemoryStore };
