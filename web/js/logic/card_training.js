// Exercices de calcul avec les cartes, fiche CCA (port de modules/card_training.py).
// 36 cartes de l'As au 9 : leur somme vaut 180.
import { Rng } from "../core/rng.js";
import { SUITS, Card } from "./cards.js";

export const TARGET = 180;
export const EXERCISES = {
  ex1: "Exercice 1 : 0 → 180",
  ex2: "Exercice 2 : 180 → 0",
  ex3: "Exercice 3 : 0 → 180 → 0",
};

export function trainingDeck(rng = new Rng()) {
  const deck = [];
  for (const suit of SUITS) for (let rank = 1; rank <= 9; rank++) deck.push(new Card(rank, suit));
  rng.shuffle(deck);
  return deck;
}

export class CardExercise {
  constructor({ exercise = "ex1", mode = "chaque", rng = new Rng(), length = null } = {}) {
    this.exercise = exercise;
    this.mode = mode;
    this.rng = rng;
    this.length = length;
    this.steps = [];
    if (exercise === "ex1") this._addPhase(0, "+");
    else if (exercise === "ex2") this._addPhase(TARGET, "-");
    else if (exercise === "ex3") { this._addPhase(0, "+"); this._addPhase(TARGET, "-"); }
    else throw new Error(`Exercice inconnu : ${exercise}`);
    if (length) this.steps = this.steps.slice(0, length);
    this._placeCheckpoints();
    this.index = 0;
    this.errors = 0;
    this.finished = false;
    this.failed = false;
  }

  _addPhase(start, op) {
    let total = start;
    for (const card of trainingDeck(this.rng)) {
      const before = total;
      total = op === "+" ? total + card.pipValue : total - card.pipValue;
      this.steps.push({ card, op, before, after: total, checkpoint: true });
    }
  }

  _placeCheckpoints() {
    if (this.mode === "chaque") return;
    for (const s of this.steps) s.checkpoint = false;
    let i = this.rng.randint(3, 7);
    while (i < this.steps.length) {
      this.steps[i].checkpoint = true;
      i += this.rng.randint(4, 8);
    }
    this.steps[this.steps.length - 1].checkpoint = true;
    if (this.exercise === "ex3" && !this.length) this.steps[35].checkpoint = true;
  }

  get startTotal() { return this.steps[0].before; }
  get current() { return this.index >= this.steps.length ? null : this.steps[this.index]; }
  get cardsTotal() { return this.steps.length; }

  advance() {
    const step = this.current;
    if (!step) return;
    if (step.checkpoint) throw new Error("Une saisie est attendue sur cette carte.");
    this.index += 1;
  }

  submit(answer) {
    const step = this.current;
    if (!step) throw new Error("Exercice terminé.");
    const ok = answer !== null && answer !== undefined && answer === step.after;
    const detail = this.mode === "chaque" || this.index === 0
      ? `${step.before} ${step.op} ${step.card.pipValue} = ${step.after}`
      : `le total exact après cette carte est ${step.after}`;
    let expl;
    if (ok) {
      expl = `Exact : ${detail}.`;
      this.index += 1;
      if (this.index >= this.steps.length) this.finished = true;
    } else {
      this.errors += 1;
      this.failed = true;
      this.finished = true;
      const given = answer === null || answer === undefined ? "rien" : String(answer);
      expl = `Erreur : ${detail}, tu as écrit ${given}. Recommence l'exercice !`;
    }
    return { correct: ok, expected: step.after, given: answer, explanation: expl };
  }

  get success() { return this.finished && !this.failed; }
}
