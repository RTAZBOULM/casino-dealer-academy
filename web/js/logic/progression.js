// Progression : XP, grades, régularité et objectifs (port de modules/progression.py).
import { GRADES } from "./config.js";
import { pyRound } from "../core/num.js";

export const BASE_XP = {
  mental: 40, multiplication: 40, chips: 45, cards: 80, blackjack: 60, exam: 150, ranked: 100,
};

export function gradeFor(xp) {
  let idx = 0;
  GRADES.forEach(([floor], i) => { if (xp >= floor) idx = i; });
  const [floor, name] = GRADES[idx];
  const [nextFloor, nextName] = idx + 1 < GRADES.length ? GRADES[idx + 1] : [null, null];
  return {
    index: idx, name, xp, floor, nextFloor, nextName,
    get progress() {
      if (nextFloor === null) return 1;
      return Math.max(0, Math.min(1, (xp - floor) / (nextFloor - floor)));
    },
  };
}

/** Date locale au format AAAA-MM-JJ. */
export function isoDate(d = new Date()) {
  const p = (x) => String(x).padStart(2, "0");
  return `${d.getFullYear()}-${p(d.getMonth() + 1)}-${p(d.getDate())}`;
}

export function dayStreak(days, today = new Date()) {
  const s = new Set(days);
  const d = new Date(today.getFullYear(), today.getMonth(), today.getDate());
  if (!s.has(isoDate(d))) d.setDate(d.getDate() - 1);
  let streak = 0;
  while (s.has(isoDate(d))) {
    streak += 1;
    d.setDate(d.getDate() - 1);
  }
  return streak;
}

export function computeXp(module, correct, errors, { duration = 0, targetTime = null,
  bestStreak = 0, daysStreak = 0 } = {}) {
  const answers = correct + errors;
  if (answers === 0) return 0;
  const accuracy = correct / answers;
  let xp = (BASE_XP[module] ?? 40) * accuracy;
  if (targetTime && duration && duration < targetTime && accuracy >= 0.8) {
    xp *= 1 + 0.5 * (1 - duration / targetTime);
  }
  xp += Math.min(bestStreak, 20);
  xp *= 1 + 0.05 * Math.min(daysStreak, 7);
  return pyRound(xp);
}

export function objectives(db) {
  const anyAttempt = (module, exercise = null, pred = () => true) =>
    db.attempts({ module, exercise }).some(pred);
  const rate = (module) => {
    const rows = db.attempts({ module });
    const c = rows.reduce((a, r) => a + r.correct, 0);
    const e = rows.reduce((a, r) => a + r.errors, 0);
    return c + e >= 20 ? c / (c + e) : 0;
  };
  const bjClean = db.attempts({ module: "blackjack" }).filter((a) => a.errors === 0 && a.correct > 0);
  return [
    ["Réussir l'exercice 1 des cartes (0 → 180)", anyAttempt("cards", "ex1", (a) => a.success)],
    ["Réussir l'exercice 3 sans erreur", anyAttempt("cards", "ex3", (a) => a.success)],
    ["Exercice 3 en moins de 3 minutes", anyAttempt("cards", "ex3", (a) => a.success && a.duration < 180)],
    ["90 % de réussite aux tables de multiplication", rate("multiplication") >= 0.9],
    ["10 coups de blackjack sans faute", bjClean.length >= 10],
    ["Composer 20 montants en jetons", db.attempts({ module: "chips" }).reduce((a, r) => a + r.correct, 0) >= 20],
    ["Obtenir « Maîtrisé » à l'examen", anyAttempt("exam", null, (a) => (a.details.score ?? 0) >= 80)],
  ];
}
