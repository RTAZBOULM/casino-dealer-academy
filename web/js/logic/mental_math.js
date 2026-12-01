// Calcul mental du croupier (port de modules/mental_math.py).
import { Rng } from "../core/rng.js";
import { formatEuros, floorDiv } from "../core/num.js";
import { Question, n, fmt } from "./questions.js";

export const LEVELS = {
  1: "1 · Additions",
  2: "2 · Soustractions, euros",
  3: "3 · Demi-euros, paiements",
  4: "4 · Enchaînements",
};
export const SERIES_LENGTH = 10;

function level1(rng) {
  if (rng.random() < 0.5) {
    const a = rng.randint(11, 99), b = rng.randint(2, 99);
    return new Question(`${a} + ${b} = ?`, n(a + b), `${a} + ${b} = ${a + b}`);
  }
  const nums = [0, 1, 2].map(() => rng.randint(2, 30));
  const s = nums.reduce((x, y) => x + y, 0);
  const txt = nums.join(" + ");
  return new Question(`${txt} = ?`, n(s), `${txt} = ${s}`);
}

function level2(rng) {
  const kind = rng.choice(["sub", "sub", "money_add", "money_sub"]);
  if (kind === "sub") {
    const a = rng.randint(60, 250);
    const b = rng.randint(7, a - 5);
    return new Question(`${a} − ${b} = ?`, n(a - b), `${a} − ${b} = ${a - b}`);
  }
  if (kind === "money_add") {
    const a = rng.choice([5, 10, 15, 20, 25, 35, 40, 75]);
    const b = rng.choice([10, 25, 50, 60, 100, 125]);
    return new Question(`Un joueur mise ${a} € puis ajoute ${b} €. Mise totale ?`,
      n(a + b), `${a} € + ${b} € = ${a + b} €`, { money: true });
  }
  const a = rng.choice([100, 150, 200, 250, 300, 500]);
  const b = rng.choice([15, 35, 45, 65, 85, 125, 175]);
  return new Question(`Un joueur a ${a} € de jetons et perd ${b} €. Combien lui reste-t-il ?`,
    n(a - b), `${a} € − ${b} € = ${a - b} €`, { money: true });
}

function level3(rng) {
  const kind = rng.choice(["half_add", "half_sub", "bj32", "bj32", "bj65", "double"]);
  if (kind === "half_add") {
    const a = n(rng.randint(5, 80) + 0.5);
    const b = n(rng.randint(3, 60) + 0.5 * rng.randint(0, 1));
    return new Question(`${fmt(a)} € + ${fmt(b)} € = ?`, a + b,
      `${fmt(a)} + ${fmt(b)} = ${fmt(a + b)}`, { money: true });
  }
  if (kind === "half_sub") {
    const a = n(rng.randint(60, 200) + 0.5 * rng.randint(0, 1));
    const b = n(rng.randint(5, 50) + 0.5);
    return new Question(`${fmt(a)} € − ${fmt(b)} € = ?`, a - b,
      `${fmt(a)} − ${fmt(b)} = ${fmt(a - b)}`, { money: true });
  }
  if (kind === "bj32") {
    const bet = rng.choice([5, 7, 9, 11, 13, 15, 17, 25, 35, 45, 55, 75, 85, 125]);
    const gain = floorDiv(n(bet) * 3, 2);
    return new Question(`Blackjack payé 3 contre 2 sur une mise de ${bet} €. Gain ?`, gain,
      `${bet} × 1,5 = ${bet} + ${fmt(floorDiv(n(bet), 2))} = ${formatEuros(gain)}`, { money: true });
  }
  if (kind === "bj65") {
    const bet = rng.choice([5, 10, 15, 20, 25, 30, 40, 50, 75, 100]);
    const gain = floorDiv(n(bet) * 6, 5);
    return new Question(`Blackjack payé 6 contre 5 sur une mise de ${bet} €. Gain ?`, gain,
      `${bet} × 6 ÷ 5 = ${bet} × 1,2 = ${formatEuros(gain)}`, { money: true });
  }
  const bet = rng.choice([10, 15, 20, 25, 35, 40, 50, 75]);
  return new Question(`Un joueur double sa mise de ${bet} € et gagne (1:1). Gain total ?`,
    n(bet * 2), `Mise doublée : ${bet} × 2 = ${bet * 2} €, payée 1:1 → ${bet * 2} €`, { money: true });
}

function level4(rng) {
  const kind = rng.choice(["chain", "chain", "table"]);
  if (kind === "chain") {
    const [a, b, c, d] = [0, 1, 2, 3].map(() => rng.randint(5, 60));
    let total = a + b - c + d;
    if (total < 0) {
      total = a + b + c + d;
      return new Question(`${a} + ${b} + ${c} + ${d} = ?`, n(total), `= ${total}`);
    }
    return new Question(`${a} + ${b} − ${c} + ${d} = ?`, n(total),
      `${a} + ${b} = ${a + b} ; − ${c} = ${a + b - c} ; + ${d} = ${total}`);
  }
  const bets = [0, 1, 2].map(() => rng.choice([10, 15, 20, 25, 40, 50]));
  const bj = rng.randrange(3);
  const gains = bets.map((b, i) => (i === bj ? floorDiv(n(b) * 3, 2) : n(b)));
  const total = gains.reduce((x, y) => x + y, 0);
  const parts = bets.map((b, i) =>
    `joueur ${i + 1} : ${b} €` + (i === bj ? " (blackjack 3:2)" : " (1:1)")).join(", ");
  const expl = gains.map(formatEuros).join(" + ") + ` = ${formatEuros(total)}`;
  return new Question(`Trois gagnants — ${parts}. Total à payer ?`, total, expl, { money: true });
}

const GENERATORS = { 1: level1, 2: level2, 3: level3, 4: level4 };

export function generate(level, rng = new Rng()) {
  const q = GENERATORS[Math.max(1, Math.min(4, level))](rng);
  q.category = "mental";
  return q;
}

export function series(level, rng = new Rng(), length = SERIES_LENGTH) {
  return Array.from({ length }, () => generate(level, rng));
}
