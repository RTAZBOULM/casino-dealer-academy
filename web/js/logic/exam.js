// Examen de fin de formation (port de modules/exam.py).
// extra.type : "number" | "cards" | "stack" | "chips".
import { Rng } from "../core/rng.js";
import { formatEuros, floorDiv, pyRound } from "../core/num.js";
import * as mentalMath from "./mental_math.js";
import * as multiplication from "./multiplication.js";
import { BlackjackRules, Hand, resolve } from "./blackjack.js";
import { trainingDeck } from "./card_training.js";
import { SUITS, Card } from "./cards.js";
import { describe, randomAmount, randomStack, total, optimalComposition } from "./chip_training.js";
import { Question, n } from "./questions.js";

export const DURATION = 12 * 60;
export const QUESTION_COUNT = 25;

export const CATEGORY_NAMES = {
  mental: "Calcul mental",
  cards: "Addition / soustraction des cartes",
  multiplication: "Tables de multiplication",
  roulette: "Paiements à la roulette",
  blackjack: "Paiements au blackjack",
  chips: "Composition des jetons",
  multi: "Gestion de plusieurs joueurs",
};

export const PLAN = [["mental", 4], ["cards", 3], ["multiplication", 4], ["roulette", 3],
  ["blackjack", 4], ["chips", 4], ["multi", 3]];

export const VERDICTS = [[80, "Maîtrisé"], [50, "En progression"], [0, "Insuffisant"]];

export function verdict(score) {
  for (const [floor, name] of VERDICTS) if (score >= floor) return name;
  return "Insuffisant";
}

function cardsQuestion(rng) {
  const cards = trainingDeck(rng).slice(0, rng.randint(6, 9));
  const sum = cards.reduce((a, c) => a + c.pipValue, 0);
  let q;
  if (rng.random() < 0.5) {
    q = new Question("Additionnez les cartes à partir de 0. Total ?", n(sum),
      cards.map((c) => c.pipValue).join(" + ") + ` = ${sum}`, { category: "cards" });
  } else {
    const s = 180 - sum;
    q = new Question("Partez de 180 et soustrayez les cartes. Résultat ?", n(s),
      "180 − " + cards.map((c) => c.pipValue).join(" − ") + ` = ${s}`, { category: "cards" });
  }
  q.extra = { type: "cards", cards };
  return q;
}

function randomHand(rng, target) {
  const ranks = { bj: [[1, 13]], 20: [[10, 13], [12, 13]], 19: [[10, 9], [13, 9]],
    18: [[10, 8], [9, 9]], 17: [[10, 7], [12, 7]] };
  const [r1, r2] = rng.choice(ranks[target]);
  return new Hand({ cards: [new Card(r1, rng.choice(SUITS)), new Card(r2, rng.choice(SUITS))] });
}

function blackjackQuestion(rng, rules) {
  const bet = rng.choice([5, 10, 15, 20, 25, 35, 40, 50, 75, 100]);
  const kind = rng.choice(["bj", "win", "win", "double", "dealer_bj"]);
  const player = randomHand(rng, kind === "bj" ? "bj" : "20");
  const dealer = randomHand(rng, kind === "dealer_bj" ? "bj" : rng.choice(["18", "19", "17"]));
  player.bet = n(bet);
  if (kind === "double") {
    player.bet *= 2;
    player.doubled = true;
    player.cards = [new Card(5, "♠"), new Card(6, "♥"), new Card(9, "♦")];
  }
  const out = resolve(player, dealer, rules);
  const desc = {
    bj: `Le joueur a misé ${bet} € et obtient un blackjack. Le croupier fait ${dealer.total}.`,
    win: `Le joueur a misé ${bet} € et fait 20. Le croupier fait ${dealer.total}.`,
    double: `Le joueur a misé ${bet} €, double, et fait 20. Le croupier fait ${dealer.total}.`,
    dealer_bj: `Le joueur a misé ${bet} € et fait 20. Le croupier a un blackjack.`,
  }[kind];
  return new Question(desc + " Combien payez-vous ? (0 si rien)", out.gain, out.explanation,
    { category: "blackjack", money: true, extra: { type: "number" } });
}

function multiQuestion(rng, rules) {
  const [num, den] = rules.bjRatio;
  const k = rng.randint(2, 4);
  const bets = Array.from({ length: k }, () => rng.choice([10, 15, 20, 25, 40, 50, 60, 100]));
  const bjIdx = rng.random() < 0.6 ? rng.randrange(k) : -1;
  const gains = [];
  const parts = [];
  bets.forEach((b, i) => {
    let g;
    if (i === bjIdx) {
      g = floorDiv(n(b) * num, den);
      g -= g % 50;
      parts.push(`box ${i + 1} : ${b} € (blackjack)`);
    } else {
      g = n(b);
      parts.push(`box ${i + 1} : ${b} € (gagne 1:1)`);
    }
    gains.push(g);
  });
  const s = gains.reduce((a, b) => a + b, 0);
  return new Question(
    `${k} joueurs gagnent — ` + parts.join(", ") + ". Montant total à sortir de votre rack ?",
    s, gains.map(formatEuros).join(" + ") + ` = ${formatEuros(s)}`,
    { category: "multi", money: true, extra: { type: "number" } });
}

function chipsQuestion(rng, compose, levels = null) {
  levels = levels || [2, 3];
  if (compose) {
    const amount = randomAmount(rng.choice(levels), rng);
    return new Question(`Composez ${formatEuros(amount)} avec les jetons du rack.`, amount,
      `Par exemple : ${describe(optimalComposition(amount))}.`,
      { category: "chips", money: true, extra: { type: "chips" } });
  }
  const stack = randomStack(rng.choice(levels), rng);
  const s = total(stack);
  return new Question("Quelle est la valeur totale de cette pile de jetons ?", s,
    `${describe(stack)} = ${formatEuros(s)}`,
    { category: "chips", money: true, extra: { type: "stack", stack } });
}

export const EXAM_LEVELS = { mental: [2, 3, 4], multiplication: [2, 3, 4], roulette: [1, 2, 3], chips: [2, 3] };

export function buildExam({ rules = null, rng = null, plan = null, levels = null } = {}) {
  rng = rng || new Rng();
  rules = rules || new BlackjackRules();
  const lv = { ...EXAM_LEVELS, ...(levels || {}) };
  const qs = [];
  for (const [cat, count] of plan || PLAN) {
    for (let i = 0; i < count; i++) {
      let q;
      if (cat === "mental") q = mentalMath.generate(rng.choice(lv.mental), rng);
      else if (cat === "cards") q = cardsQuestion(rng);
      else if (cat === "multiplication") {
        q = multiplication.generate(rng.choice(lv.multiplication), rng);
        q.time_limit = null;
      } else if (cat === "roulette") q = multiplication.generateRoulette(rng.choice(lv.roulette), rng);
      else if (cat === "blackjack") q = blackjackQuestion(rng, rules);
      else if (cat === "chips") q = chipsQuestion(rng, i % 2 === 0, lv.chips);
      else q = multiQuestion(rng, rules);
      q.category = cat;
      if (!q.extra.type) q.extra.type = "number";
      qs.push(q);
    }
  }
  rng.shuffle(qs);
  return qs;
}

/** records : [{category, correct, duration}] */
export function buildReport(records, totalQuestions, totalTime) {
  const correct = records.filter((r) => r.correct).length;
  const errors = records.length - correct;
  const unanswered = Math.max(0, totalQuestions - records.length);
  const score = totalQuestions ? pyRound((correct / totalQuestions) * 100) : 0;
  const avg = records.length ? records.reduce((a, r) => a + r.duration, 0) / records.length : 0;
  const byCat = {};
  for (const r of records) {
    const c = (byCat[r.category] ||= [0, 0]);
    c[0] += r.correct ? 1 : 0;
    c[1] += 1;
  }
  const strengths = [], weaknesses = [];
  for (const cat of Object.keys(byCat).sort()) {
    const [ok, tot] = byCat[cat];
    const name = CATEGORY_NAMES[cat] ?? cat;
    if (tot && ok / tot >= 0.8) strengths.push(`${name} (${ok}/${tot})`);
    else if (tot && ok / tot < 0.6) weaknesses.push(`${name} (${ok}/${tot})`);
  }
  if (unanswered) weaknesses.push(`Rapidité : ${unanswered} question(s) sans réponse dans le temps`);
  return { score, total_time: totalTime, correct, errors, unanswered, avg_time: avg,
    verdict: verdict(score), by_category: byCat, strengths, weaknesses };
}
