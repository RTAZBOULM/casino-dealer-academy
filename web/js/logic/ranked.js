// Parties classées : rangs Cuivre → Champion et points de rang (port de modules/ranked.py).
import { floorDiv, pyRound } from "../core/num.js";

export const TIERS = [
  ["Cuivre", "#C0653A"],
  ["Bronze", "#B08D57"],
  ["Argent", "#C9CED6"],
  ["Or", "#E3B53B"],
  ["Platine", "#5FC9C4"],
  ["Émeraude", "#2FBF71"],
  ["Diamant", "#8FA8FF"],
];
export const CHAMPION = ["Champion", "#E8456B"];
export const ROMAN = ["V", "IV", "III", "II", "I"];

export const DIVISIONS = 5;
export const DIVISION_RP = 100;
export const TIER_RP = DIVISIONS * DIVISION_RP;
export const CHAMPION_RP = TIERS.length * TIER_RP;

export const WIN_SCORE = 60;
export const PLACEMENT_MATCHES = 5;
export const PLACEMENT_CAP = 2000;
export const SHIELD_MATCHES = 2;

export const RANKED_PLAN = [["mental", 2], ["cards", 2], ["multiplication", 2], ["roulette", 2],
  ["blackjack", 2], ["chips", 1], ["multi", 1]];
export const RANKED_QUESTIONS = RANKED_PLAN.reduce((a, [, c]) => a + c, 0);

export class RankInfo {
  constructor(tier, name, division, label, color, rp, floor, nextFloor, nextLabel) {
    Object.assign(this, { tier, name, division, label, color, rp, floor, nextFloor, nextLabel });
  }
  get roman() { return this.division === null ? "" : ROMAN[this.division]; }
  get progress() {
    if (this.nextFloor === null) return 1;
    return Math.max(0, Math.min(1, (this.rp - this.floor) / (this.nextFloor - this.floor)));
  }
  get step() { return floorDiv(Math.min(this.rp, CHAMPION_RP), DIVISION_RP); }
}

export function rankFor(rp) {
  rp = Math.max(0, Math.trunc(rp));
  if (rp >= CHAMPION_RP) {
    const [name, color] = CHAMPION;
    return new RankInfo(TIERS.length, name, null, name, color, rp, CHAMPION_RP, null, null);
  }
  const d = floorDiv(rp, DIVISION_RP);
  const tier = floorDiv(d, DIVISIONS), div = d % DIVISIONS;
  const [name, color] = TIERS[tier];
  const floor = d * DIVISION_RP;
  const nf = floor + DIVISION_RP;
  const nextLabel = nf >= CHAMPION_RP ? CHAMPION[0]
    : `${TIERS[floorDiv(nf, TIER_RP)][0]} ${ROMAN[floorDiv(nf, DIVISION_RP) % DIVISIONS]}`;
  return new RankInfo(tier, name, div, `${name} ${ROMAN[div]}`, color, rp, floor, nf, nextLabel);
}

export const tierFloor = (rank) => rank.tier * TIER_RP;

export const BANDS = [
  { name: "Facile", duration: 300, levels: { mental: [1, 2], multiplication: [1, 2], roulette: [1], chips: [1, 2] } },
  { name: "Moyen", duration: 240, levels: { mental: [2, 3], multiplication: [2, 3], roulette: [1, 2], chips: [2, 3] } },
  { name: "Difficile", duration: 210, levels: { mental: [3, 4], multiplication: [3, 4], roulette: [2, 3], chips: [3, 4] } },
];

export function bandFor(rp, placed = true) {
  if (!placed) return BANDS[1];
  const tier = rankFor(rp).tier;
  return tier <= 1 ? BANDS[0] : tier <= 3 ? BANDS[1] : BANDS[2];
}

export function rpDelta(score, winStreak = 0) {
  score = Math.max(0, Math.min(100, Math.trunc(score)));
  if (score >= WIN_SCORE) return 20 + floorDiv(score - WIN_SCORE, 4) + Math.min(2 * winStreak, 6);
  return -(15 + floorDiv(WIN_SCORE - score, 4));
}

export function placementRp(scores) {
  if (!scores.length) return 0;
  const avg = scores.reduce((a, b) => a + b, 0) / scores.length;
  return Math.min(PLACEMENT_CAP, pyRound(avg * 20));
}

const STATE_KEYS = ["rp", "matches", "wins", "losses", "streak", "best_rp", "shield", "placed", "placement"];

export class RankedState {
  constructor() {
    this.rp = 0;
    this.matches = 0;
    this.wins = 0;
    this.losses = 0;
    this.streak = 0;
    this.best_rp = 0;
    this.shield = 0;
    this.placed = false;
    this.placement = [];
  }
  toDict() {
    const d = {};
    for (const k of STATE_KEYS) d[k] = k === "placement" ? [...this.placement] : this[k];
    return d;
  }
  static fromDict(d) {
    const st = new RankedState();
    for (const k of STATE_KEYS) if (d && k in d) st[k] = d[k];
    st.placement = [...(st.placement || [])];
    return st;
  }
  get rank() { return this.placed ? rankFor(this.rp) : null; }
  get bestRank() { return this.placed ? rankFor(this.best_rp) : null; }
  get label() {
    if (!this.placed) return `Non classé · placement ${this.placement.length}/${PLACEMENT_MATCHES}`;
    return this.rank.label;
  }
  get winRate() { return this.matches ? (this.wins / this.matches) * 100 : 0; }
}

export function applyMatch(state, score) {
  score = Math.max(0, Math.min(100, Math.trunc(score)));
  const won = score >= WIN_SCORE;
  state.matches += 1;
  if (won) state.wins += 1; else state.losses += 1;
  const base = { score, won, promoted: false, demoted: false, tier_up: false, shielded: false,
    placement_done: false, placement_count: 0 };

  if (!state.placed) {
    state.placement.push(score);
    state.streak = won ? state.streak + 1 : 0;
    const done = state.placement.length >= PLACEMENT_MATCHES;
    if (done) {
      state.placed = true;
      state.rp = placementRp(state.placement);
      state.best_rp = state.rp;
      state.shield = 0;
    }
    return { ...base, old_rp: 0, new_rp: state.rp, delta: 0, old_rank: null, new_rank: state.rank,
      placement_done: done, placement_count: state.placement.length };
  }

  const oldRp = state.rp;
  const old = rankFor(oldRp);
  const delta = rpDelta(score, state.streak);
  let newRp = Math.max(0, oldRp + delta);
  let shielded = false;
  if (state.shield > 0) {
    if (delta < 0 && newRp < tierFloor(old)) {
      newRp = tierFloor(old);
      shielded = true;
    }
    state.shield -= 1;
  }
  const nw = rankFor(newRp);
  state.rp = newRp;
  state.streak = won ? state.streak + 1 : 0;
  state.best_rp = Math.max(state.best_rp, newRp);
  const tierUp = nw.tier > old.tier;
  if (tierUp) state.shield = SHIELD_MATCHES;
  return { ...base, old_rp: oldRp, new_rp: newRp, delta: newRp - oldRp, old_rank: old, new_rank: nw,
    promoted: nw.step > old.step, demoted: nw.step < old.step, tier_up: tierUp, shielded };
}
