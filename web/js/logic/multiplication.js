// Tables x5, x8, x11, x17, x35 et paiements de roulette (port de modules/multiplication.py).
import { Rng } from "../core/rng.js";
import { Question, n } from "./questions.js";

export const MULTIPLIERS = [5, 8, 11, 17, 35];
export const FACTORS = Array.from({ length: 20 }, (_, i) => i + 1);

export const LEVELS = {
  1: ["1 · x5 et x8", [5, 8], null],
  2: ["2 · x5, x8, x11", [5, 8, 11], null],
  3: ["3 · x17 et x35", [17, 35], null],
  4: ["4 · Toutes, 8 s max", MULTIPLIERS, 8.0],
};

export const ROULETTE_BETS = [
  ["plein", 35, "un numéro"],
  ["cheval", 17, "deux numéros"],
  ["transversale pleine", 11, "trois numéros"],
  ["carré", 8, "quatre numéros"],
  ["sixain", 5, "six numéros"],
];
export const ROULETTE_LEVELS = {
  1: "1 · Une mise, ≤ 10 €",
  2: "2 · Une mise, ≤ 20 €",
  3: "3 · Deux mises gagnantes",
};
export const SERIES_LENGTH = 15;

export function table() {
  const t = {};
  for (const m of MULTIPLIERS) t[m] = FACTORS.map((f) => m * f);
  return t;
}

export function generate(level, rng = new Rng()) {
  const [, mults, limit] = LEVELS[Math.max(1, Math.min(4, level))];
  const m = rng.choice(mults);
  const f = rng.choice(FACTORS);
  const [a, b] = rng.random() < 0.5 ? [m, f] : [f, m];
  return new Question(`${a} × ${b} = ?`, n(m * f), `${a} × ${b} = ${m * f}`,
    { category: "multiplication", time_limit: limit, extra: { mult: m, factor: f } });
}

export function generateRoulette(level, rng = new Rng()) {
  level = Math.max(1, Math.min(3, level));
  if (level < 3) {
    const [name, mult, desc] = rng.choice(ROULETTE_BETS);
    const stake = level === 1 ? rng.randint(1, 10) : rng.randint(1, 20);
    const gain = stake * mult;
    return new Question(
      `Un joueur mise ${stake} € en ${name} (${desc}) sur le numéro gagnant, payé ${mult}:1. Quel est son gain ?`,
      n(gain),
      `${stake} € × ${mult} = ${gain} € de gain (la mise de ${stake} € reste au joueur).`,
      { category: "roulette", money: true });
  }
  const [[n1, m1], [n2, m2]] = rng.sample(ROULETTE_BETS, 2);
  const s1 = rng.randint(1, 20), s2 = rng.randint(1, 20);
  const gain = s1 * m1 + s2 * m2;
  return new Question(
    `Le numéro sort. Le joueur gagne ${s1} € en ${n1} (${m1}:1) et ${s2} € en ${n2} (${m2}:1). Gain total ?`,
    n(gain), `${s1} × ${m1} = ${s1 * m1} ; ${s2} × ${m2} = ${s2 * m2} ; total ${gain} €`,
    { category: "roulette", money: true });
}

export function series(level, roulette = false, rng = new Rng(), length = SERIES_LENGTH) {
  const gen = roulette ? generateRoulette : generate;
  return Array.from({ length }, () => gen(level, rng));
}
