// Logique du blackjack côté croupier (port de modules/blackjack.py).
// Vue du croupier : box 1 à sa gauche ; distribution box 1 → 5,
// règlement de sa droite vers sa gauche (box 5 → 1).
import { Rng } from "../core/rng.js";
import { formatEuros } from "../core/num.js";
import { DEFAULT_RULES } from "./config.js";
import { Shoe } from "./cards.js";

export const PAYOUTS = { "3:2": [3, 2], "6:5": [6, 5], "1:1": [1, 1] };
export const PLAYER_NAMES = ["Hugo", "Léa", "Malik", "Chloé", "Victor"];

export const LEVELS = {
  1: { name: "Débutant", players: 2, bets: [500, 1000, 2000, 2500, 5000],
    double: false, split: false, help: true, time: null },
  2: { name: "Intermédiaire", players: 4,
    bets: [500, 700, 1000, 1500, 2000, 2500, 3500, 4000, 5000, 7500, 10000],
    double: true, split: false, help: true, time: null },
  3: { name: "Expert", players: 5,
    bets: [500, 900, 1100, 1500, 1700, 2500, 3500, 4500, 5500, 7500, 12500, 15000, 20000],
    double: true, split: true, help: false, time: 150 },
};

const RULE_KEYS = Object.keys(DEFAULT_RULES);

export class BlackjackRules {
  constructor(d = {}) {
    const merged = { ...DEFAULT_RULES, ...(d || {}) };
    for (const k of RULE_KEYS) this[k] = merged[k];
  }
  static fromDict(d) { return new BlackjackRules(d); }
  get bjRatio() { return PAYOUTS[this.blackjack_payout] ?? [3, 2]; }
}

/** [total, soft] : soft si un As compte pour 11. */
export function handValue(cards) {
  const hard = cards.reduce((s, c) => s + c.bjValue, 0);
  if (cards.some((c) => c.rank === 1) && hard + 10 <= 21) return [hard + 10, true];
  return [hard, false];
}

export class Hand {
  constructor({ cards = [], bet = 0, doubled = false, fromSplit = false } = {}) {
    this.cards = cards;
    this.bet = bet;
    this.doubled = doubled;
    this.fromSplit = fromSplit;
    this.stood = false;
    this.collected = false;
  }
  get total() { return handValue(this.cards)[0]; }
  get isSoft() { return handValue(this.cards)[1]; }
  get isBlackjack() { return this.cards.length === 2 && this.total === 21 && !this.fromSplit; }
  get isBust() { return this.total > 21; }
  get isPair() { return this.cards.length === 2 && this.cards[0].bjValue === this.cards[1].bjValue; }
  get finished() {
    return this.stood || this.isBust || this.total === 21 || (this.doubled && this.cards.length >= 3);
  }
  label() {
    if (this.isBlackjack) return "Blackjack";
    const [t, soft] = handValue(this.cards);
    if (t > 21) return `Crevé (${t})`;
    if (soft && t < 21) return `${t - 10}/${t}`;
    return String(t);
  }
}

export function announcementOk(text, hand) {
  const t = (text || "").trim().toLowerCase().replace(/\s/g, "");
  if (!t) return false;
  const [total, soft] = handValue(hand.cards);
  if (hand.isBlackjack) return ["bj", "blackjack", "black-jack", "21"].includes(t);
  if (total > 21) return [String(total), "crevé", "creve", "brûlé", "brule", "bust"].includes(t);
  if (t === String(total)) return true;
  if (soft && total < 21) {
    for (const sep of ["/", "ou", "-"]) if (t === `${total - 10}${sep}${total}`) return true;
  }
  return false;
}

export function dealerShouldHit(hand, rules) {
  const [total, soft] = handValue(hand.cards);
  if (total < 17) return true;
  return total === 17 && soft && rules.dealer_hits_soft17;
}

export function basicStrategy(hand, up, canDouble, canSplit) {
  const d = up.rank !== 1 ? up.bjValue : 11;
  const [total, soft] = handValue(hand.cards);
  const two = hand.cards.length === 2;
  if (canSplit && two && hand.isPair) {
    const v = hand.cards[0].bjValue;
    if (v === 1 || v === 8) return "split";
    if (v === 9 && [2, 3, 4, 5, 6, 8, 9].includes(d)) return "split";
    if (v === 7 && d <= 7) return "split";
    if (v === 6 && d <= 6) return "split";
    if (v === 4 && (d === 5 || d === 6)) return "split";
    if ((v === 2 || v === 3) && d <= 7) return "split";
  }
  const dbl = canDouble && two;
  if (soft) {
    if (total >= 19) return "stand";
    if (total === 18) {
      if (dbl && d >= 3 && d <= 6) return "double";
      return [2, 7, 8].includes(d) ? "stand" : "hit";
    }
    if (total === 17) return dbl && d >= 3 && d <= 6 ? "double" : "hit";
    if (total === 15 || total === 16) return dbl && d >= 4 && d <= 6 ? "double" : "hit";
    return dbl && d >= 5 && d <= 6 ? "double" : "hit";
  }
  if (total >= 17) return "stand";
  if (total >= 13 && total <= 16) return d <= 6 ? "stand" : "hit";
  if (total === 12) return d >= 4 && d <= 6 ? "stand" : "hit";
  if (total === 11) return dbl && d <= 10 ? "double" : "hit";
  if (total === 10) return dbl && d <= 9 ? "double" : "hit";
  if (total === 9) return dbl && d >= 3 && d <= 6 ? "double" : "hit";
  return "hit";
}

export const SETTLE_LABELS = { payer: "Payer", ramasser: "Ramasser", egalite: "Égalité" };

export const roundDownToChip = (cents) => cents - (cents % 50);

const outcome = (kind, action, gain, explanation) => ({ kind, action, gain, explanation });

export function resolve(hand, dealer, rules) {
  const bet = hand.bet;
  const betTxt = formatEuros(bet);
  if (hand.isBust) {
    return outcome("creve", "ramasser", 0, `Main crevée (${hand.total}) : la mise de ${betTxt} est perdue.`);
  }
  if (hand.isBlackjack && dealer.isBlackjack) {
    return outcome("egalite", "egalite", 0, "Blackjack contre blackjack : égalité, la mise est rendue.");
  }
  if (hand.isBlackjack) {
    const [num, den] = rules.bjRatio;
    const exact = (bet * num) / den;
    const gain = roundDownToChip(Math.trunc(exact));
    let expl = `Blackjack payé ${num} contre ${den} : ${betTxt} × ${num} ÷ ${den} = ${formatEuros(gain)}`;
    if (gain !== exact) expl += " (arrondi au jeton de 0,50 € inférieur)";
    return outcome("blackjack", "payer", gain, expl + ".");
  }
  if (dealer.isBlackjack) {
    const extra = hand.doubled ? " (mise doublée comprise)" : "";
    return outcome("perd", "ramasser", 0, `Le croupier a un blackjack : la mise de ${betTxt}${extra} est perdue.`);
  }
  if (dealer.isBust) {
    return outcome("gagne", "payer", bet, `Le croupier crève (${dealer.total}) : gain 1:1 = ${betTxt}.`);
  }
  if (hand.total > dealer.total) {
    return outcome("gagne", "payer", bet, `${hand.total} contre ${dealer.total} : gain 1:1 = ${betTxt}.`);
  }
  if (hand.total < dealer.total) {
    return outcome("perd", "ramasser", 0, `${hand.total} contre ${dealer.total} : la mise de ${betTxt} est perdue.`);
  }
  if (rules.push_rule === "perdue") {
    return outcome("perd", "ramasser", 0, `Égalité à ${hand.total} : selon la règle de la table, le croupier gagne.`);
  }
  return outcome("egalite", "egalite", 0, `Égalité à ${hand.total} : la mise de ${betTxt} reste au joueur.`);
}

const dealEvent = (target, card, faceUp = true) => ({ target, card, faceUp });

export class Round {
  constructor(rules, bets, shoe = null, level = 2, rng = null) {
    this.rules = rules;
    this.rng = rng || new Rng();
    this.shoe = shoe || new Shoe(rules.decks, this.rng);
    this.level = level;
    const lv = LEVELS[level] || LEVELS[2];
    this.canDouble = rules.allow_double && lv.double;
    this.canSplit = rules.allow_split && lv.split;
    this.seats = bets.map((b, i) => ({ index: i, name: PLAYER_NAMES[i], hands: [new Hand({ bet: b })] }));
    this.dealer = new Hand();
    this.holeCard = null;
    this.phase = "bets";
    this.turn = null; // [seat, hand]
  }

  _draw() { return this.shoe.draw(); }
  handAt(seat, hand) { return this.seats[seat].hands[hand]; }
  *allHands() {
    for (const s of this.seats) for (let h = 0; h < s.hands.length; h++) yield [s.index, h, s.hands[h]];
  }

  initialDeal() {
    const events = [];
    for (const s of this.seats) {
      const c = this._draw();
      s.hands[0].cards.push(c);
      events.push(dealEvent(["seat", s.index, 0], c));
    }
    const c = this._draw();
    this.dealer.cards.push(c);
    events.push(dealEvent(["dealer"], c));
    for (const s of this.seats) {
      const c2 = this._draw();
      s.hands[0].cards.push(c2);
      events.push(dealEvent(["seat", s.index, 0], c2));
    }
    if (!this.rules.european) {
      this.holeCard = this._draw();
      events.push(dealEvent(["dealer"], this.holeCard, false));
    }
    this.phase = "deal";
    return events;
  }

  get upCard() { return this.dealer.cards[0]; }

  dealerPeekBlackjack() {
    if (this.rules.european || !this.holeCard) return false;
    if (![10, 1].includes(this.upCard.bjValue)) return false;
    return handValue([this.upCard, this.holeCard])[0] === 21;
  }

  startPlayers() {
    this.phase = "players";
    this.turn = [0, 0];
    this._skipFinished();
  }

  _skipFinished() {
    while (this.turn) {
      const hand = this.handAt(...this.turn);
      if (hand.cards.length === 1) return;
      if (!hand.finished) return;
      this._nextHand();
    }
  }

  _nextHand() {
    const [s, h] = this.turn;
    if (h + 1 < this.seats[s].hands.length) this.turn = [s, h + 1];
    else if (s + 1 < this.seats.length) this.turn = [s + 1, 0];
    else this.turn = null;
  }

  currentHand() { return this.turn ? this.handAt(...this.turn) : null; }

  playerDecision() {
    const hand = this.currentHand();
    if (!hand) return "none";
    if (hand.cards.length === 1) return "card";
    const seat = this.seats[this.turn[0]];
    const canSplit = this.canSplit && seat.hands.length === 1;
    return basicStrategy(hand, this.upCard, this.canDouble, canSplit);
  }

  applyDecision(decision) {
    const [s, h] = this.turn;
    const hand = this.handAt(s, h);
    const events = [];
    if (decision === "stand") {
      hand.stood = true;
    } else if (decision === "hit" || decision === "card") {
      const c = this._draw();
      hand.cards.push(c);
      events.push(dealEvent(["seat", s, h], c));
      if (hand.fromSplit && hand.cards[0].rank === 1 && hand.cards.length === 2) hand.stood = true;
    } else if (decision === "double") {
      hand.bet *= 2;
      hand.doubled = true;
      const c = this._draw();
      hand.cards.push(c);
      events.push(dealEvent(["seat", s, h], c));
      hand.stood = true;
    } else if (decision === "split") {
      const second = hand.cards.pop();
      hand.fromSplit = true;
      this.seats[s].hands.push(new Hand({ cards: [second], bet: hand.bet, fromSplit: true }));
      const c = this._draw();
      hand.cards.push(c);
      events.push(dealEvent(["seat", s, h], c));
      if (hand.cards[0].rank === 1) hand.stood = true;
    } else {
      throw new Error(decision);
    }
    if (hand.finished) {
      this._nextHand();
      this._skipFinished();
    }
    return events;
  }

  startDealer() {
    this.phase = "dealer";
    this.turn = null;
    if (this.holeCard) {
      this.dealer.cards.push(this.holeCard);
      this.holeCard = null;
      return [];
    }
    const c = this._draw();
    this.dealer.cards.push(c);
    return [dealEvent(["dealer"], c)];
  }

  dealerNeedsToPlay() {
    for (const [, , h] of this.allHands()) if (!h.isBust && !h.isBlackjack) return true;
    return false;
  }

  dealerHit() {
    const c = this._draw();
    this.dealer.cards.push(c);
    return dealEvent(["dealer"], c);
  }

  startSettlement() { this.phase = "settle"; }

  settlementOrder() {
    const order = [];
    for (const s of [...this.seats].reverse()) {
      for (let h = s.hands.length - 1; h >= 0; h--) {
        if (!s.hands[h].collected) order.push([s.index, h]);
      }
    }
    return order;
  }

  outcome(seat, hand) { return resolve(this.handAt(seat, hand), this.dealer, this.rules); }

  autoplay() {
    this.initialDeal();
    this.startPlayers();
    while (this.turn) this.applyDecision(this.playerDecision());
    this.startDealer();
    if (this.dealerNeedsToPlay() && !this.dealer.isBlackjack) {
      while (dealerShouldHit(this.dealer, this.rules)) this.dealerHit();
    }
    this.startSettlement();
  }
}

export function randomBets(level, nPlayers, rules, rng = new Rng()) {
  let pool = [...(LEVELS[level] || LEVELS[2]).bets];
  if (rules.blackjack_payout === "6:5") {
    pool = pool.filter((b) => b % 500 === 0);
    if (!pool.length) pool = [500, 1000, 2500];
  }
  return Array.from({ length: nPlayers }, () => rng.choice(pool));
}

export function situationRound(rules, level = 2, nPlayers = 4, rng = new Rng(), tries = 40) {
  const shoe = new Shoe(rules.decks, rng);
  let best = null;
  for (let i = 0; i < tries; i++) {
    const r = new Round(rules, randomBets(level, nPlayers, rules, rng), shoe, level, rng);
    r.autoplay();
    let winners = 0;
    for (const [s, h] of r.allHands()) if (r.outcome(s, h).action === "payer") winners++;
    if (winners) return r;
    best = r;
    if (shoe.needsShuffle) shoe.shuffle();
  }
  return best;
}
