// Contexte partagé : sauvegarde, sons, règles, XP et rang (port de ui/context.py).
import { Database } from "../core/storage.js";
import { SoundPlayer } from "../core/sound.js";
import { BlackjackRules } from "../logic/blackjack.js";
import { computeXp, dayStreak, gradeFor, isoDate } from "../logic/progression.js";
import { RankedState, applyMatch } from "../logic/ranked.js";

class Emitter {
  constructor() { this.handlers = {}; }
  on(evt, fn) { (this.handlers[evt] ||= []).push(fn); return () => this.off(evt, fn); }
  off(evt, fn) { this.handlers[evt] = (this.handlers[evt] || []).filter((f) => f !== fn); }
  emit(evt, ...args) { for (const fn of this.handlers[evt] || []) fn(...args); }
}

export class AppContext extends Emitter {
  constructor(db = new Database()) {
    super();
    this.db = db;
    this.settings = db.settings();
    this.sound = new SoundPlayer(this.settings.sound !== false);
  }

  rules() { return BlackjackRules.fromDict(this.db.rules()); }

  save(settings, rules) {
    this.settings = settings;
    this.db.set("settings", settings);
    this.db.set("rules", rules);
    this.sound.enabled = settings.sound !== false;
    this.emit("rules_changed");
  }

  speed() { return Number(this.settings.animation_speed ?? 1); }

  daysStreak() { return dayStreak(this.db.practiceDays()); }

  /** Enregistre un essai, calcule l'XP et signale une montée de grade. */
  record({ module, exercise = "", level = 1, duration = 0, correct = 0, errors = 0, success = false,
    bestStreak = 0, targetTime = null, details = {} }) {
    const before = gradeFor(this.db.totalXp());
    const days = this.db.practiceDays();
    const today = isoDate();
    const streak = dayStreak(days.includes(today) ? days : [...days, today]);
    const xp = computeXp(module, correct, errors, { duration, targetTime, bestStreak, daysStreak: streak });
    this.db.addAttempt({ module, exercise, level, duration, correct, errors, success, xp, details });
    const after = gradeFor(this.db.totalXp());
    this.emit("xp_changed");
    if (after.index > before.index) {
      this.sound.play("levelup");
      this.emit("grade_up", after.name);
    }
    return xp;
  }

  rankedState() { return RankedState.fromDict(this.db.get("ranked", null)); }

  /** Applique une partie classée ; renvoie [résultat, xp]. */
  recordRanked(score, duration, correct, errors, details = {}) {
    const state = this.rankedState();
    const res = applyMatch(state, score);
    this.db.set("ranked", state.toDict());
    const info = { score, rp: res.new_rp, delta: res.delta, won: res.won, ...details };
    const xp = this.record({ module: "ranked", exercise: "classee", level: 1, duration, correct, errors,
      success: res.won, details: info });
    if (res.placement_done) {
      this.sound.play("levelup");
      this.emit("rank_changed", "placement", res.new_rank.label);
    } else if (res.promoted) {
      this.sound.play("levelup");
      this.emit("rank_changed", "promotion", res.new_rank.label);
    } else if (res.demoted) {
      this.emit("rank_changed", "retrogradation", res.new_rank.label);
    }
    return [res, xp];
  }
}
