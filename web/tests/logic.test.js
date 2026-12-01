// Tests de la logique métier (port de tests/test_logic.py). Lancer : node --test web/tests/
import { test } from "node:test";
import assert from "node:assert/strict";

import { Rng } from "../js/core/rng.js";
import { formatEuros, parseEuros, pyRound, fmtTime } from "../js/core/num.js";
import { Database, MemoryStore } from "../js/core/storage.js";
import { Card, Shoe, fullDeck } from "../js/logic/cards.js";
import * as cardTraining from "../js/logic/card_training.js";
import * as chips from "../js/logic/chip_training.js";
import * as mental from "../js/logic/mental_math.js";
import * as mult from "../js/logic/multiplication.js";
import * as bj from "../js/logic/blackjack.js";
import * as exam from "../js/logic/exam.js";
import * as prog from "../js/logic/progression.js";
import * as rk from "../js/logic/ranked.js";

const mapObj = (m) => Object.fromEntries([...m.entries()].map(([k, v]) => [String(k), v]));

test("format et lecture des euros", () => {
  assert.equal(formatEuros(3750), "37,50 €");
  assert.equal(formatEuros(1000), "10 €");
  assert.equal(formatEuros(123450), "1 234,50 €");
  assert.equal(formatEuros(-250), "-2,50 €");
  assert.equal(parseEuros("37,5"), 3750);
  assert.equal(parseEuros("37.50 €"), 3750);
  assert.equal(parseEuros("1 250"), 125000);
  assert.equal(parseEuros("abc"), null);
  assert.equal(parseEuros(""), null);
  assert.equal(parseEuros("12abc"), null);
  assert.equal(fmtTime(65.3), "01:05,3");
  assert.equal(fmtTime(3.04), "00:03,0");
});

test("arrondi façon Python", () => {
  assert.equal(pyRound(2.5), 2);
  assert.equal(pyRound(3.5), 4);
  assert.equal(pyRound(-0.5) + 0, 0);
  assert.equal(pyRound(2.6), 3);
});

test("jeu complet et sabot", () => {
  assert.equal(fullDeck().length, 52);
  const shoe = new Shoe(6, new Rng(1));
  assert.equal(shoe.length, 312);
  for (let i = 0; i < 250; i++) shoe.draw();
  assert.ok(shoe.needsShuffle);
});

test("les 36 cartes d'entraînement font 180", () => {
  const deck = cardTraining.trainingDeck(new Rng(3));
  assert.equal(deck.length, 36);
  assert.equal(deck.reduce((a, c) => a + c.pipValue, 0), 180);
  assert.ok(deck.every((c) => c.rank >= 1 && c.rank <= 9));
});

for (const [ex, start, end, length] of [["ex1", 0, 180, 36], ["ex2", 180, 0, 36], ["ex3", 0, 0, 72]]) {
  test(`exercice des cartes ${ex} complet`, () => {
    const e = new cardTraining.CardExercise({ exercise: ex, mode: "chaque", rng: new Rng(5) });
    assert.equal(e.cardsTotal, length);
    assert.equal(e.startTotal, start);
    while (!e.finished) assert.ok(e.submit(e.current.after).correct);
    assert.ok(e.success);
    assert.equal(e.steps.at(-1).after, end);
    if (ex === "ex3") assert.equal(e.steps[35].after, 180);
  });
}

test("une erreur fait échouer l'exercice des cartes", () => {
  const e = new cardTraining.CardExercise({ exercise: "ex1", rng: new Rng(5) });
  const res = e.submit(e.current.after + 1);
  assert.ok(!res.correct && e.failed && e.finished);
  assert.match(res.explanation, /Recommence/);
});

test("mode surprise des cartes", () => {
  for (let seed = 0; seed < 20; seed++) {
    const e = new cardTraining.CardExercise({ exercise: "ex3", mode: "surprise", rng: new Rng(seed) });
    assert.ok(e.steps.at(-1).checkpoint && e.steps[35].checkpoint);
    assert.ok(e.steps.filter((s) => s.checkpoint).length < e.cardsTotal);
    assert.throws(() => {
      const ex = new cardTraining.CardExercise({ exercise: "ex1", mode: "surprise", rng: new Rng(seed) });
      while (!ex.current.checkpoint) ex.advance();
      ex.advance();
    });
    while (!e.finished) {
      if (e.current.checkpoint) assert.ok(e.submit(e.current.after).correct);
      else e.advance();
    }
    assert.ok(e.success);
  }
});

test("les réponses du calcul mental sont cohérentes", () => {
  const rng = new Rng(11);
  for (let level = 1; level <= 4; level++) {
    for (const q of mental.series(level, rng, 200)) {
      assert.ok(q.check(q.answerText().replace(" €", "")), `${q.prompt} -> ${q.answerText()}`);
      assert.ok(Number.isInteger(q.answer));
    }
  }
});

test("tables de multiplication conformes à la fiche", () => {
  const t = mult.table();
  assert.equal(t[17][7], 136);
  assert.equal(t[35][19], 700);
  assert.equal(t[11][8], 99);
  const q = mult.generate(1, new Rng(2));
  assert.ok([5, 8].includes(q.extra.mult));
  assert.equal(mult.generate(4, new Rng(2)).time_limit, 8);
});

test("question de roulette", () => {
  const rng = new Rng(4);
  for (let lv = 1; lv <= 3; lv++) {
    for (let i = 0; i < 50; i++) {
      const q = mult.generateRoulette(lv, rng);
      assert.ok(q.money && q.answer % 100 === 0);
      assert.ok(q.check(q.answerText()));
    }
  }
});

test("composition optimale des jetons", () => {
  assert.deepEqual(mapObj(chips.optimalComposition(18750)),
    { 10000: 1, 5000: 1, 2500: 1, 1000: 1, 200: 1, 50: 1 });
  assert.deepEqual(mapObj(chips.optimalComposition(4000)), { 2000: 2 });
  assert.deepEqual([...chips.optimalComposition(18750).keys()], [10000, 5000, 2500, 1000, 200, 50]);
  assert.equal(chips.total(chips.optimalComposition(123450)), 123450);
  assert.throws(() => chips.optimalComposition(125));
  assert.equal(chips.describe([2000, 2000, 50]), "2 × 20 € + 1 × 0,50 €");
});

test("messages de vérification du paiement", () => {
  const ok = chips.checkPayment(2250, [2000, 200, 50]);
  assert.ok(ok.exact && ok.adapted);
  const short = chips.checkPayment(2250, [2000]);
  assert.ok(!short.exact && short.message.includes("manque"));
  const many = chips.checkPayment(2500, Array(5).fill(500));
  assert.ok(many.exact && !many.adapted);
  assert.match(chips.checkPayment(1000, []).message, /aucun jeton/);
});

const H = (ranks, bet = 1000) => new bj.Hand({ cards: ranks.map((r) => new Card(r, "♠")), bet });

test("valeurs des mains", () => {
  assert.deepEqual(bj.handValue(H([1, 6]).cards), [17, true]);
  assert.deepEqual(bj.handValue(H([1, 6, 10]).cards), [17, false]);
  assert.ok(H([1, 13]).isBlackjack);
  assert.ok(H([10, 5, 9]).isBust);
  assert.equal(H([1, 6]).label(), "7/17");
  assert.equal(H([10, 5, 9]).label(), "Crevé (24)");
  assert.ok(bj.announcementOk("7/17", H([1, 6])));
  assert.ok(bj.announcementOk("7 ou 17", H([1, 6])));
  assert.ok(bj.announcementOk("17", H([1, 6])));
  assert.ok(bj.announcementOk("bj", H([1, 12])));
  assert.ok(!bj.announcementOk("16", H([1, 6])));
});

test("paiements du blackjack", () => {
  const rules = new bj.BlackjackRules();
  const dealer = H([10, 8]);
  assert.equal(bj.resolve(H([1, 13], 1500), dealer, rules).gain, 2250);
  const rules65 = new bj.BlackjackRules({ blackjack_payout: "6:5" });
  assert.equal(bj.resolve(H([1, 13], 2500), dealer, rules65).gain, 3000);
  assert.equal(bj.resolve(H([1, 13], 700), dealer, rules).gain, 1050);
  const r65 = bj.resolve(H([1, 13], 700), dealer, rules65);
  assert.equal(r65.gain, 800);
  assert.match(r65.explanation, /arrondi/);
  const win = bj.resolve(H([10, 10], 2000), dealer, rules);
  assert.ok(win.action === "payer" && win.gain === 2000);
  assert.equal(bj.resolve(H([10, 8]), dealer, rules).action, "egalite");
  assert.equal(bj.resolve(H([10, 8]), dealer, new bj.BlackjackRules({ push_rule: "perdue" })).action, "ramasser");
  assert.equal(bj.resolve(H([10, 5, 9]), H([10, 6, 10]), rules).action, "ramasser");
  assert.equal(bj.resolve(H([10, 6, 5]), H([1, 10]), rules).action, "ramasser");
  assert.equal(bj.resolve(H([1, 10]), H([1, 10]), rules).action, "egalite");
});

test("règles du croupier", () => {
  const s17 = new bj.BlackjackRules();
  const h17 = new bj.BlackjackRules({ dealer_hits_soft17: true });
  assert.ok(bj.dealerShouldHit(H([10, 6]), s17));
  assert.ok(!bj.dealerShouldHit(H([1, 6]), s17));
  assert.ok(bj.dealerShouldHit(H([1, 6]), h17));
  assert.ok(!bj.dealerShouldHit(H([10, 7]), h17));
});

test("stratégie de base", () => {
  const up = (r) => new Card(r, "♥");
  assert.equal(bj.basicStrategy(H([10, 6]), up(10), true, true), "hit");
  assert.equal(bj.basicStrategy(H([10, 6]), up(5), true, true), "stand");
  assert.equal(bj.basicStrategy(H([6, 5]), up(6), true, true), "double");
  assert.equal(bj.basicStrategy(H([8, 8]), up(10), true, true), "split");
  assert.equal(bj.basicStrategy(H([10, 10]), up(6), true, true), "stand");
  assert.equal(bj.basicStrategy(H([6, 5]), up(6), false, false), "hit");
});

test("coups complets cohérents (200 graines)", () => {
  for (let seed = 0; seed < 200; seed++) {
    const rng = new Rng(seed);
    const rules = new bj.BlackjackRules({ european: seed % 2 === 0 });
    const r = new bj.Round(rules, bj.randomBets(3, 5, rules, rng), null, 3, rng);
    r.autoplay();
    assert.equal(r.phase, "settle");
    assert.ok(r.dealer.cards.length >= 2);
    if (r.dealerNeedsToPlay() && !r.dealer.isBlackjack) assert.ok(!bj.dealerShouldHit(r.dealer, rules));
    for (const [s, h, hand] of r.allHands()) {
      assert.ok(hand.cards.length >= 2);
      const out = r.outcome(s, h);
      assert.ok(["payer", "ramasser", "egalite"].includes(out.action));
      assert.equal(out.gain % 50, 0);
    }
  }
});

test("règlement de droite à gauche", () => {
  const r = new bj.Round(new bj.BlackjackRules(), [1000, 2000, 3000], null, 1, new Rng(1));
  r.autoplay();
  assert.deepEqual(r.settlementOrder().map(([s]) => s), [2, 1, 0]);
});

test("une situation a au moins un gagnant", () => {
  for (let seed = 0; seed < 10; seed++) {
    const r = bj.situationRound(new bj.BlackjackRules(), 2, 4, new Rng(seed));
    assert.ok([...r.allHands()].some(([s, h]) => r.outcome(s, h).action === "payer"));
  }
});

test("examen : construction et bilan", () => {
  const qs = exam.buildExam({ rng: new Rng(2) });
  assert.equal(qs.length, exam.QUESTION_COUNT);
  assert.deepEqual(new Set(qs.map((q) => q.category)), new Set(Object.keys(exam.CATEGORY_NAMES)));
  for (const q of qs) {
    assert.ok(["number", "cards", "stack", "chips"].includes(q.extra.type));
    if (q.extra.type !== "chips") assert.ok(q.check(q.answerText()), q.prompt);
  }
  const recs = qs.map((q, i) => ({ category: q.category, correct: i % 5 !== 0, duration: 10 }));
  const rep = exam.buildReport(recs, qs.length, 250);
  assert.ok(rep.score === 80 && rep.verdict === "Maîtrisé");
  assert.equal(exam.verdict(49), "Insuffisant");
  assert.equal(exam.verdict(50), "En progression");
});

test("grades et XP", () => {
  assert.equal(prog.gradeFor(0).name, "Débutant");
  assert.equal(prog.gradeFor(1600).name, "Croupier junior");
  assert.equal(prog.gradeFor(9000).progress, 1);
  assert.ok(prog.computeXp("cards", 36, 0, { duration: 100, targetTime: 200 }) >
    prog.computeXp("cards", 36, 0, { duration: 300, targetTime: 200 }));
  assert.equal(prog.computeXp("mental", 0, 0), 0);
  const days = ["2026-11-28", "2026-11-29", "2026-11-30"];
  assert.equal(prog.dayStreak(days, new Date(2026, 10, 30)), 3);
  assert.equal(prog.dayStreak(days, new Date(2026, 11, 1)), 3);
  assert.equal(prog.dayStreak(days, new Date(2026, 11, 5)), 0);
});

test("sauvegarde : aller-retour", () => {
  const db = new Database(new MemoryStore());
  db.addAttempt({ module: "cards", exercise: "ex3", level: 1, duration: 150, correct: 72, errors: 0, success: true, xp: 120, details: { x: 1 } });
  db.addAttempt({ module: "mental", duration: 30, correct: 8, errors: 2, xp: 30 });
  const s = db.summary();
  assert.ok(s.attempts === 2 && s.xp === 150 && s.best_time === 150);
  assert.equal(Math.round(s.rate), 98);
  db.set("rules", { blackjack_payout: "6:5" });
  assert.equal(db.rules().blackjack_payout, "6:5");
  const objs = prog.objectives(db);
  assert.ok(objs[1][1] && objs[2][1]);
  // persistance et export / import
  const store = db.store;
  const db2 = new Database(store);
  assert.equal(db2.totalXp(), 150);
  const db3 = new Database(new MemoryStore());
  db3.importJson(db.exportJson());
  assert.equal(db3.attempts().length, 2);
  assert.equal(db3.addAttempt({ module: "mental" }), 3);
  assert.throws(() => db3.importJson('{"foo": 1}'));
});

test("rangs : paliers", () => {
  assert.equal(rk.rankFor(0).label, "Cuivre V");
  assert.equal(rk.rankFor(99).label, "Cuivre V");
  assert.equal(rk.rankFor(100).label, "Cuivre IV");
  assert.equal(rk.rankFor(499).label, "Cuivre I");
  assert.equal(rk.rankFor(500).label, "Bronze V");
  assert.equal(rk.rankFor(1745).label, "Or III");
  assert.equal(rk.rankFor(3499).label, "Diamant I");
  const r = rk.rankFor(3500);
  assert.ok(r.label === "Champion" && r.nextFloor === null && r.progress === 1);
  assert.equal(rk.rankFor(450).nextLabel, "Bronze V");
  assert.equal(rk.rankFor(3450).nextLabel, "Champion");
  assert.ok(Math.abs(rk.rankFor(1745).progress - 0.45) < 1e-9);
});

test("bornes des points de rang", () => {
  assert.equal(rk.rpDelta(100), 30);
  assert.equal(rk.rpDelta(60), 20);
  assert.equal(rk.rpDelta(59), -15);
  assert.equal(rk.rpDelta(0), -30);
  assert.equal(rk.rpDelta(100, 1), 32);
  assert.equal(rk.rpDelta(100, 10), 36);
  assert.equal(rk.rpDelta(40, 5), -20);
});

test("la difficulté suit le rang", () => {
  assert.equal(rk.bandFor(0, false).name, "Moyen");
  assert.equal(rk.bandFor(300).name, "Facile");
  assert.equal(rk.bandFor(1200).name, "Moyen");
  assert.equal(rk.bandFor(2100).name, "Difficile");
  const qs = exam.buildExam({ rng: new Rng(3), plan: rk.RANKED_PLAN, levels: rk.BANDS[2].levels });
  assert.ok(qs.length === rk.RANKED_QUESTIONS && qs.length === 12);
});

test("placement", () => {
  const st = new rk.RankedState();
  let res;
  for (const score of [80, 60, 40, 70, 50]) res = rk.applyMatch(st, score);
  assert.ok(st.placed && res.placement_done && st.rp === 1200);
  assert.ok(st.label === "Argent III" && st.matches === 5 && st.wins === 3);
  const st2 = new rk.RankedState();
  for (let i = 0; i < 5; i++) rk.applyMatch(st2, 100);
  assert.equal(st2.rp, rk.PLACEMENT_CAP);
});

const placed = (rp) => rk.RankedState.fromDict({ rp, placed: true });

test("promotion, rétrogradation et plancher", () => {
  let st = placed(90);
  let res = rk.applyMatch(st, 100);
  assert.ok(res.promoted && st.rp === 120 && res.new_rank.label === "Cuivre IV");
  res = rk.applyMatch(st, 0);
  assert.ok(res.demoted && st.rp === 90 && st.streak === 0);
  st = placed(10);
  rk.applyMatch(st, 0);
  assert.equal(st.rp, 0);
});

test("bonus de série", () => {
  const st = placed(200);
  const deltas = Array.from({ length: 5 }, () => rk.applyMatch(st, 60).delta);
  assert.deepEqual(deltas, [20, 22, 24, 26, 26]);
});

test("protection après une montée de rang", () => {
  const st = placed(490);
  let res = rk.applyMatch(st, 100);
  assert.ok(res.tier_up && st.shield === rk.SHIELD_MATCHES && st.rp === 520);
  res = rk.applyMatch(st, 0);
  assert.ok(res.shielded && st.rp === 500 && st.shield === 1);
  rk.applyMatch(st, 0);
  assert.ok(st.rp === 500 && st.shield === 0);
  rk.applyMatch(st, 0);
  assert.ok(st.rp === 470 && st.label === "Cuivre I");
});

test("état classé : aller-retour et remise à zéro", () => {
  const st = rk.RankedState.fromDict({ rp: 1234, matches: 9, wins: 6, losses: 3, streak: 2,
    best_rp: 1300, shield: 1, placed: true, placement: [50, 60, 70, 80, 90] });
  assert.deepEqual(rk.RankedState.fromDict(st.toDict()).toDict(), st.toDict());
  assert.deepEqual(rk.RankedState.fromDict(null).toDict(), new rk.RankedState().toDict());
  const db = new Database(new MemoryStore());
  db.set("ranked", st.toDict());
  db.reset();
  assert.equal(db.get("ranked"), null);
});
