// Composition et décomposition de montants en jetons (port de modules/chip_training.py).
// La composition adaptée utilise le moins de jetons possible (programmation
// dynamique : l'algorithme glouton se trompe, 40 € = 20 + 20).
import { Rng } from "../core/rng.js";
import { formatEuros } from "../core/num.js";
import { CHIP_VALUES } from "./config.js";

export const UNIT = 50;
export const LEVELS = {
  1: "1 · Ronds, jusqu'à 100 €",
  2: "2 · Entiers, jusqu'à 250 €",
  3: "3 · Avec 0,50, jusqu'à 600 €",
  4: "4 · Gros montants",
};
export const SERIES_LENGTH = 8;
export const TOLERANCE = 2;

const cache = new Map();

/** Composition minimale {valeur: nombre}, valeurs décroissantes (Map ordonnée). */
export function optimalComposition(amount, values = CHIP_VALUES) {
  if (amount < 0 || amount % UNIT) throw new Error(`Montant impossible à composer : ${amount}`);
  const key = amount + "|" + values.join(",");
  if (cache.has(key)) return new Map(cache.get(key));
  const result = new Map();
  if (amount === 0) return result;
  const big = Math.max(...values);
  let head = 0;
  while (amount - head * big > 2 * big) head += 1;
  const rest = amount - head * big;
  const units = rest / UNIT;
  const coinUnits = values.map((v) => v / UNIT).sort((a, b) => b - a);
  const INF = 1e9;
  const best = new Array(units + 1).fill(INF);
  best[0] = 0;
  const choice = new Array(units + 1).fill(0);
  for (let u = 1; u <= units; u++) {
    for (const c of coinUnits) {
      if (c <= u && best[u - c] + 1 < best[u]) {
        best[u] = best[u - c] + 1;
        choice[u] = c;
      }
    }
  }
  const counts = {};
  if (head) counts[big] = head;
  let u = units;
  while (u > 0) {
    const c = choice[u];
    counts[c * UNIT] = (counts[c * UNIT] || 0) + 1;
    u -= c;
  }
  for (const v of Object.keys(counts).map(Number).sort((a, b) => b - a)) result.set(v, counts[v]);
  cache.set(key, result);
  return new Map(result);
}

const asMap = (chips) => {
  if (chips instanceof Map) return chips;
  const m = new Map();
  for (const v of chips) m.set(v, (m.get(v) || 0) + 1);
  return m;
};

export function total(chips) {
  if (chips instanceof Map) {
    let s = 0;
    for (const [v, k] of chips) s += v * k;
    return s;
  }
  return chips.reduce((a, b) => a + b, 0);
}

export function count(chips) {
  if (chips instanceof Map) {
    let s = 0;
    for (const k of chips.values()) s += k;
    return s;
  }
  return chips.length;
}

export function describe(chips) {
  const m = asMap(chips);
  if (!m.size) return "aucun jeton";
  return [...m.entries()].filter(([, k]) => k).sort((a, b) => b[0] - a[0])
    .map(([v, k]) => `${k} × ${formatEuros(v)}`).join(" + ");
}

export function checkPayment(target, given, tolerance = TOLERANCE) {
  const givenTotal = total(given);
  const opt = target % UNIT === 0 ? optimalComposition(target) : new Map();
  const optCount = count(opt);
  const exact = givenTotal === target;
  const adapted = exact && given.length <= optCount + tolerance;
  let msg;
  if (!exact) {
    const diff = givenTotal - target;
    if (!given.length) {
      msg = `Paiement incomplet : aucun jeton. Il fallait payer ${formatEuros(target)}.`;
    } else if (diff < 0) {
      msg = `Paiement incomplet : ${formatEuros(givenTotal)} donnés au lieu de ` +
        `${formatEuros(target)} (il manque ${formatEuros(-diff)}).`;
    } else {
      msg = `Trop payé : ${formatEuros(givenTotal)} donnés au lieu de ` +
        `${formatEuros(target)} (${formatEuros(diff)} de trop).`;
    }
    msg += ` Composition conseillée : ${describe(opt)}.`;
  } else if (!adapted) {
    msg = `Montant exact (${formatEuros(target)}), mais ${given.length} jetons utilisés. ` +
      `Plus rapide et plus lisible : ${describe(opt)} (${optCount} jetons).`;
  } else if (given.length > optCount) {
    msg = `Exact ! ${formatEuros(target)}. Possible aussi en ${optCount} jetons : ${describe(opt)}.`;
  } else {
    msg = `Parfait : ${formatEuros(target)} en ${given.length} jeton(s).`;
  }
  return {
    exact, adapted, ok: exact, given_total: givenTotal, target,
    given_count: given.length, optimal_count: optCount, optimal: opt, message: msg,
  };
}

export function randomAmount(level, rng = new Rng()) {
  level = Math.max(1, Math.min(4, level));
  if (level === 1) return rng.randint(1, 20) * 500;
  if (level === 2) return rng.randint(6, 250) * 100;
  if (level === 3) return rng.randint(20, 1200) * UNIT;
  return rng.randint(1000, 5000) * UNIT;
}

export function randomStack(level, rng = new Rng()) {
  level = Math.max(1, Math.min(4, level));
  const pools = {
    1: [100, 500, 1000, 2500],
    2: [100, 200, 500, 1000, 2000, 2500, 5000],
    3: [50, 100, 200, 500, 1000, 2000, 2500, 5000, 10000],
    4: CHIP_VALUES,
  };
  const size = { 1: [3, 5], 2: [4, 7], 3: [5, 9], 4: [6, 12] }[level];
  const len = rng.randint(size[0], size[1]);
  const stack = Array.from({ length: len }, () => rng.choice(pools[level]));
  return stack.sort((a, b) => b - a);
}
