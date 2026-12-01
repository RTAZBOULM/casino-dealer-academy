// Cartes, jeux et sabot (port de modules/cards.py). Rangs : 1 = As ... 13 = Roi.
import { Rng } from "../core/rng.js";

export const SUITS = ["♠", "♥", "♦", "♣"];
export const SUIT_NAMES = { "♠": "pique", "♥": "cœur", "♦": "carreau", "♣": "trèfle" };
const RED_SUITS = new Set(["♥", "♦"]);
const RANK_LABELS = { 1: "A", 11: "V", 12: "D", 13: "R" };
const RANK_NAMES = { 1: "As", 11: "Valet", 12: "Dame", 13: "Roi" };

export class Card {
  constructor(rank, suit) {
    this.rank = rank;
    this.suit = suit;
    Object.freeze(this);
  }
  get label() { return RANK_LABELS[this.rank] ?? String(this.rank); }
  get name() { return `${RANK_NAMES[this.rank] ?? String(this.rank)} de ${SUIT_NAMES[this.suit]}`; }
  get isRed() { return RED_SUITS.has(this.suit); }
  get isFace() { return this.rank >= 11; }
  get pipValue() { return this.rank; }
  get bjValue() { return Math.min(this.rank, 10); }
  toString() { return `${this.label}${this.suit}`; }
}

export function fullDeck() {
  const deck = [];
  for (const suit of SUITS) for (let rank = 1; rank <= 13; rank++) deck.push(new Card(rank, suit));
  return deck;
}

export class Shoe {
  constructor(decks = 6, rng = new Rng(), penetration = 0.75) {
    this.decks = Math.max(1, Math.trunc(decks));
    this.rng = rng;
    this.penetration = penetration;
    this.cards = [];
    this.shuffle();
  }
  shuffle() {
    this.cards = [];
    for (let i = 0; i < this.decks; i++) this.cards.push(...fullDeck());
    this.rng.shuffle(this.cards);
    this.cutIndex = Math.trunc(this.cards.length * (1 - this.penetration));
  }
  get needsShuffle() { return this.cards.length <= this.cutIndex; }
  draw() {
    if (!this.cards.length) this.shuffle();
    return this.cards.pop();
  }
  get length() { return this.cards.length; }
}
