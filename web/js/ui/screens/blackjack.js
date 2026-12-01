// Simulateur blackjack : l'apprenti tient la place du croupier (port de ui/blackjack_table.py).
// Table vue depuis la place du croupier (en bas) : boxes en arc, sabot à gauche,
// défausse à droite, rack de jetons devant lui.
// Déroulé : mises → distribution → annonces → jeu des joueurs → croupier →
// règlement de droite à gauche (ramasser, payer au rack, égalité) → bilan.
import { h, clear, button, Segmented, Feedback, Chronometer, screenHeader, fmtTime } from "../dom.js";
import { Scene, Item } from "../scene.js";
import { chipItem, rackChip } from "../chiptable.js";
import { paintCard, paintCardBack, CARD_W, CARD_H } from "../../draw/cards.js";
import { TITLE_FONT, NUM_FONT, font, roundRect } from "../../draw/color.js";
import { Rng } from "../../core/rng.js";
import { formatEuros } from "../../core/num.js";
import { COLORS, CHIP_VALUES, PAYOUT_LABELS } from "../../logic/config.js";
import { Shoe } from "../../logic/cards.js";
import * as bj from "../../logic/blackjack.js";
import * as ct from "../../logic/chip_training.js";

// ------------------------------------------------------------------ géométrie
const VIEW = { x: 28, y: 84, w: 1544, h: 816 }; // partie utile de la scène 1600 × 900
const CENTER = [800, 830]; // place du croupier
const RX = 610, RY = 530; // arc des boxes
const BOX_ANGLES = [150, 120, 90, 60, 30]; // box 1 (première base) à gauche du croupier
const SHOE_POS = [165, 712];
const DISCARD_POS = [1435, 712];
const DEALER_CARDS = [800, 702];
const RACK_Y = 844;
const RACK_X0 = 800 - 4.5 * 64;
const CARD_SCALE = 1.2;
const CW = CARD_W * CARD_SCALE, CH = CARD_H * CARD_SCALE;
const BOX_FOR_PLAYERS = { 1: [2], 2: [1, 3], 3: [0, 2, 4], 4: [0, 1, 3, 4], 5: [0, 1, 2, 3, 4] };

const DECISION_TEXT = { hit: "« Carte ! »", stand: "« Je reste. »", double: "« Je double ! »",
  split: "« Je sépare ! »", card: "« Carte sur la 2e main »" };
const DECISION_BTN = { hit: "Donner une carte", card: "Donner une carte", stand: "Main suivante",
  double: "Doubler : mise + 1 carte", split: "Séparer la paire" };
const LOG_COLORS = { ok: COLORS.ok, ko: COLORS.ko, warn: COLORS.orange, info: COLORS.text_dim, gold: COLORS.gold_light };

const rad = (d) => (d * Math.PI) / 180;
const add = (p, q) => [p[0] + q[0], p[1] + q[1]];
const sub = (p, q) => [p[0] - q[0], p[1] - q[1]];
const mul = (p, k) => [p[0] * k, p[1] * k];
const unit = (p) => { const n = Math.hypot(p[0], p[1]) || 1; return [p[0] / n, p[1] / n]; };

const boxPos = (b) => { const th = rad(BOX_ANGLES[b]); return [CENTER[0] + RX * Math.cos(th), CENTER[1] - RY * Math.sin(th)]; };
/** Vecteur unitaire de la box vers le croupier. */
const boxDir = (b) => unit(sub(CENTER, boxPos(b)));
const boxTangent = (b) => { const th = rad(BOX_ANGLES[b]); return unit([RX * Math.sin(th), RY * Math.cos(th)]); };
const rackPos = (v) => [RACK_X0 + CHIP_VALUES.indexOf(v) * 64, RACK_Y];

// ------------------------------------------------------------------ éléments
function cardItem(card, props = {}) {
  const it = new Item({ card, flip: 0, rot: 0, highlight: false, ...props });
  it.draw = (ctx) => paintCard(ctx, it.x, it.y, CW, CH, it.card, { flip: it.flip, highlight: it.highlight, rotation: rad(it.rot) });
  return it;
}

/** Étiquette arrondie (valeur d'une main, bulle d'un joueur). */
function labelItem({ bg = "#000000", fg = "#FFFFFF", size = 15, border = null, tail = false, z = 80 } = {}) {
  const it = new Item({ text: "", bg, fg, size, border, tail, z });
  it.set = (text, color = null) => { it.text = text; if (color) it.bg = color; };
  it.draw = (ctx) => {
    if (!it.text) return;
    ctx.font = font(it.size, NUM_FONT, true);
    const w = ctx.measureText(it.text).width + 22;
    const hh = it.size * 1.25 + 8;
    const x = it.x - w / 2, y = it.y - hh / 2;
    ctx.fillStyle = "rgba(0,0,0,0.35)";
    roundRect(ctx, x + 2, y + 3, w, hh, hh / 2);
    ctx.fill();
    if (it.tail) {
      ctx.beginPath();
      ctx.moveTo(it.x - 9, y + hh - 1);
      ctx.lineTo(it.x, y + hh + 11);
      ctx.lineTo(it.x + 9, y + hh - 1);
      ctx.closePath();
      ctx.fillStyle = it.bg;
      ctx.fill();
      if (it.border) { ctx.strokeStyle = it.border; ctx.lineWidth = 1.5; ctx.stroke(); }
    }
    roundRect(ctx, x, y, w, hh, hh / 2);
    ctx.fillStyle = it.bg;
    ctx.fill();
    if (it.border) { ctx.strokeStyle = it.border; ctx.lineWidth = 1.5; ctx.stroke(); }
    ctx.fillStyle = it.fg;
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillText(it.text, it.x, it.y + 1);
  };
  return it;
}

const newHandView = () => ({ cards: [], bet: [], pay: [], label: null });

// ===========================================================================
export class BlackjackScreen {
  constructor(ctx, app) {
    this.ctx = ctx;
    this.app = app;
    this.rng = new Rng();
    this.shoe = null;
    this.shoeDecks = null;
    this.round = null;
    this.roundNo = 0;
    this.state = "idle";
    this.tok = 0;
    this.hands = new Map(); // "siège,main" -> éléments graphiques
    this.dealerCards = [];
    this.dealerLabel = null;
    this.bubbles = new Map();
    this.discardCount = 0;
    this.discardN = 0;
    this.occupied = new Map(); // box -> nom
    this.bets = new Map(); // box -> mise affichée
    this.focusBox = null;
    this.paySpot = null;
    this.correct = this.errors = 0;
    this.rules = ctx.rules();
    this.boxes = [];

    // ---- en-tête
    this.modeSeg = new Segmented([["partie", "Partie complète"], ["situations", "Situations de paiement"]], "partie");
    this.levelSeg = new Segmented(Object.entries(bj.LEVELS).map(([k, v]) => [Number(k), v.name]), 2);
    this.scoreLbl = h("div.num", { style: { padding: "4px 12px", border: "1px solid var(--border)", borderRadius: "9px",
      background: "#0B0F0D", fontSize: "20px", whiteSpace: "nowrap" } }, "✔ 0   ✘ 0");
    this.chrono = new Chronometer();

    // ---- table
    this.scene = new Scene(VIEW.w, VIEW.h, (c) => this.paintTable(c), { x: VIEW.x, y: VIEW.y });
    this.rack = CHIP_VALUES.map((v) => {
      const [x, y] = rackPos(v);
      return this.scene.add(rackChip(v, 26, 6, { x, y: y + 18, z: 5,
        onClick: () => this.rackPick(v), onDrop: (px, py) => this.rackDrop(v, px, py) }));
    });

    // ---- panneau latéral
    this.roundLbl = h("div.dim", "Aucun coup en cours");
    this.instruction = h("div.instruction", { style: { minHeight: "74px", fontSize: "17.5px", lineHeight: 1.4 } },
      "Cliquez sur « Nouveau coup » pour ouvrir la table.");
    this.answer = h("input.answer", { type: "text", inputmode: "decimal", autocomplete: "off", placeholder: "Annonce",
      onkeydown: (e) => { if (e.key === "Enter") { e.preventDefault(); this.submitAnnouncement(); } } });
    this.announceRow = h("div.row", this.answer, button("Annoncer ⏎", "primary", () => this.submitAnnouncement()));
    this.mainBtn = button("Nouveau coup   ␣", "primary big-btn", () => this.mainAction());
    this.dealerRow = h("div.bj-grid",
      button("Tirer", "orange", () => this.dealerChoice(true)),
      button("Rester", "", () => this.dealerChoice(false)));
    this.settleRow = h("div.bj-grid",
      button("Payer", "primary", () => this.settleChoice("payer")),
      button("Ramasser", "danger", () => this.settleChoice("ramasser")),
      button("Égalité", "wide", () => this.settleChoice("egalite")));
    this.payRow = h("div.col", { style: { gap: "8px" } },
      button("Valider le paiement ⏎", "primary big-btn", () => this.validatePayment()),
      button("Reprendre les jetons", "ghost", () => this.clearPayment()));
    this.feedback = new Feedback();
    this.journal = h("ul.history.bj-journal");
    const side = h("div.panel.gold.col.bj-side", this.roundLbl, this.instruction, this.announceRow, this.mainBtn,
      this.dealerRow, this.settleRow, this.payRow, this.feedback.el, h("div.dim", "JOURNAL DU COUP"), this.journal);

    this.el = h("div.screen",
      screenHeader("Simulateur blackjack", "Vous êtes le croupier : distribuez, annoncez, ramassez et payez",
        () => app.back(), this.modeSeg.el, this.levelSeg.el, this.scoreLbl, this.chrono.el),
      h("div.bj-body", h("div.bj-wrap", this.scene.canvas), side));

    this.onKey = (e) => {
      const tag = e.target.tagName;
      if (e.key === " " && !["INPUT", "TEXTAREA", "SELECT"].includes(tag)) {
        e.preventDefault();
        if (!this.mainBtn.classList.contains("hidden")) this.mainAction();
      } else if (e.key === "Enter" && this.state === "pay" && tag !== "INPUT" && tag !== "BUTTON") {
        e.preventDefault();
        this.validatePayment();
      }
    };
    ctx.on("rules_changed", () => { this.rules = ctx.rules(); this.scene.invalidate(); });
    this.setControls({ main: "Nouveau coup" });
  }

  // =================================================================
  //  Dessin du tapis
  // =================================================================
  paintTable(c) {
    c.fillStyle = "#0A0D0C";
    c.fillRect(0, 0, 1600, 900);
    const [cx, cy] = CENTER;
    // Bord rembourré
    c.beginPath();
    c.ellipse(cx, cy, 770, 735, 0, 0, Math.PI, true);
    c.closePath();
    let g = c.createLinearGradient(0, 90, 0, 840);
    g.addColorStop(0, "#3A2416");
    g.addColorStop(1, "#1C110A");
    c.fillStyle = g;
    c.fill();
    c.strokeStyle = "#120B06";
    c.lineWidth = 2;
    c.stroke();
    // Tapis
    c.beginPath();
    c.ellipse(cx, cy, 735, 700, 0, 0, Math.PI, true);
    c.closePath();
    g = c.createRadialGradient(800, 520, 0, 800, 520, 820);
    g.addColorStop(0, "#147A4A");
    g.addColorStop(0.65, COLORS.felt);
    g.addColorStop(1, COLORS.felt_dark);
    c.fillStyle = g;
    c.fill();
    c.strokeStyle = COLORS.gold_dark;
    c.lineWidth = 3;
    c.stroke();
    // Liseré doré intérieur
    c.beginPath();
    c.ellipse(cx, cy, 700, 665, 0, 0, Math.PI, true);
    c.strokeStyle = "rgba(232,210,138,0.47)";
    c.lineWidth = 2;
    c.stroke();
    // Inscriptions en arc
    const payout = PAYOUT_LABELS[this.rules.blackjack_payout] || "3 CONTRE 2";
    this.arcText(c, `BLACKJACK PAIE ${payout}`, 300, 262, 19, COLORS.felt_line);
    const s17 = this.rules.dealer_hits_soft17 ? "LE CROUPIER TIRE SUR 17 SOUPLE" : "LE CROUPIER TIRE À 16 ET RESTE À 17";
    this.arcText(c, s17, 268, 232, 12, "rgba(232,210,138,0.75)");
    if (!this.rules.european) this.arcText(c, "ASSURANCE PAIE 2 CONTRE 1", 400, 400, 13, "rgba(232,210,138,0.59)");
    for (let b = 0; b < 5; b++) this.paintBox(c, b);
    this.paintShoe(c);
    this.paintDiscard(c);
    // Rack du croupier
    const rx = RACK_X0 - 42, ry = RACK_Y - 60;
    g = c.createLinearGradient(0, ry, 0, ry + 112);
    g.addColorStop(0, "#2D1E12");
    g.addColorStop(1, "#0E0905");
    roundRect(c, rx, ry, 9 * 64 + 84, 112, 16);
    c.fillStyle = g;
    c.fill();
    c.strokeStyle = COLORS.gold_dark;
    c.lineWidth = 2;
    c.stroke();
    for (let i = 0; i < 10; i++) {
      roundRect(c, RACK_X0 + i * 64 - 29, RACK_Y - 52, 58, 96, 26);
      c.fillStyle = "rgba(0,0,0,0.27)";
      c.fill();
      c.strokeStyle = "rgba(0,0,0,0.63)";
      c.lineWidth = 1;
      c.stroke();
    }
    // Zone de paiement active
    if (this.paySpot) {
      c.save();
      c.setLineDash([9, 6]);
      c.beginPath();
      c.arc(this.paySpot[0], this.paySpot[1], 40, 0, Math.PI * 2);
      c.fillStyle = "rgba(242,140,40,0.16)";
      c.fill();
      c.strokeStyle = COLORS.orange;
      c.lineWidth = 3;
      c.stroke();
      c.restore();
    }
  }

  arcText(c, text, rx, ry, size, color) {
    c.save();
    c.font = font(size, TITLE_FONT, true);
    c.fillStyle = color;
    c.textAlign = "center";
    c.textBaseline = "middle";
    const chars = [...text];
    const widths = chars.map((ch) => c.measureText(ch).width + size * 0.12);
    const total = widths.reduce((a, b) => a + b, 0);
    const perDeg = rad(1) * rx; // longueur d'arc approximative par degré au sommet
    let angle = 90 + total / perDeg / 2;
    chars.forEach((ch, i) => {
      const w = widths[i];
      const a = angle - w / 2 / perDeg;
      const th = rad(a);
      c.save();
      c.translate(CENTER[0] + rx * Math.cos(th), CENTER[1] - ry * Math.sin(th));
      c.rotate(rad(90 - a));
      c.fillText(ch, 0, -0.3 * size);
      c.restore();
      angle -= w / perDeg;
    });
    c.restore();
  }

  paintBox(c, b) {
    const [x, y] = boxPos(b);
    const occupied = this.occupied.has(b);
    const focus = this.focusBox === b;
    c.beginPath();
    c.arc(x, y, 44, 0, Math.PI * 2);
    c.fillStyle = `rgba(0,0,0,${occupied ? 0.18 : 0.08})`;
    c.fill();
    c.strokeStyle = focus ? COLORS.orange : COLORS.felt_line;
    c.lineWidth = focus ? 4 : 2;
    c.stroke();
    if (focus) {
      c.beginPath();
      c.arc(x, y, 52, 0, Math.PI * 2);
      c.strokeStyle = "rgba(242,140,40,0.35)";
      c.lineWidth = 10;
      c.stroke();
    }
    let txt = `BOX ${b + 1}`;
    if (occupied) {
      txt += ` · ${this.occupied.get(b).toUpperCase()}`;
      if (this.bets.has(b)) txt += ` · ${this.bets.get(b)}`;
    }
    c.font = font(17, NUM_FONT, true);
    c.fillStyle = `rgba(232,210,138,${occupied ? 0.86 : 0.35})`;
    c.textAlign = "center";
    c.textBaseline = "middle";
    c.fillText(txt, x, y - 66);
  }

  paintShoe(c) {
    c.save();
    c.translate(SHOE_POS[0], SHOE_POS[1]);
    c.rotate(rad(-18));
    const g = c.createLinearGradient(-62, -78, 62, 72);
    g.addColorStop(0, "#2C2C30");
    g.addColorStop(1, "#0D0D10");
    roundRect(c, -62, -78, 124, 150, 12);
    c.fillStyle = g;
    c.fill();
    c.strokeStyle = COLORS.gold_dark;
    c.lineWidth = 2;
    c.stroke();
    paintCardBack(c, -CARD_W / 2, -CARD_H / 2 + 6, CARD_W, CARD_H);
    c.fillStyle = "rgba(0,0,0,0.47)";
    c.fillRect(-62, 40, 124, 32);
    c.font = font(12, TITLE_FONT, false);
    if ("letterSpacing" in c) c.letterSpacing = "3px";
    c.fillStyle = COLORS.gold_light;
    c.textAlign = "center";
    c.textBaseline = "middle";
    c.fillText("SABOT", 0, 56);
    if ("letterSpacing" in c) c.letterSpacing = "0px";
    c.restore();
  }

  paintDiscard(c) {
    const [dx, dy] = DISCARD_POS;
    c.save();
    c.setLineDash([7, 5]);
    roundRect(c, dx - 58, dy - 72, 116, 144, 12);
    c.fillStyle = "rgba(0,0,0,0.24)";
    c.fill();
    c.strokeStyle = "rgba(232,210,138,0.43)";
    c.lineWidth = 2;
    c.stroke();
    c.restore();
    c.save();
    c.font = font(12, TITLE_FONT, false);
    if ("letterSpacing" in c) c.letterSpacing = "3px";
    c.fillStyle = "rgba(232,210,138,0.55)";
    c.textAlign = "center";
    c.textBaseline = "middle";
    c.fillText("DÉFAUSSE", dx, dy + 72 + 13);
    c.restore();
    const n = Math.floor(Math.min(this.discardN, 40) / 2);
    for (let i = 0; i < n; i++) paintCardBack(c, dx - CARD_W / 2, dy - CARD_H / 2 - i * 0.6, CARD_W, CARD_H);
  }

  // =================================================================
  //  Outils d'interface
  // =================================================================
  alive() { const t = this.tok; return () => t === this.tok; }
  key(s, hh) { return `${s},${hh}`; }
  hv(s, hh) { return this.hands.get(this.key(s, hh)); }
  helpOn() { return bj.LEVELS[this.level].help; }

  setControls({ main = null, announce = false, dealer = false, settle = false, pay = false } = {}) {
    this.mainBtn.classList.toggle("hidden", !main);
    if (main) this.mainBtn.textContent = `${main}   ␣`;
    this.announceRow.classList.toggle("hidden", !announce);
    this.answer.disabled = !announce;
    if (announce) {
      this.answer.value = "";
      this.answer.focus({ preventScroll: true });
    } else if (document.activeElement && this.el.contains(document.activeElement)) {
      document.activeElement.blur();
    }
    this.dealerRow.classList.toggle("hidden", !dealer);
    this.settleRow.classList.toggle("hidden", !settle);
    this.payRow.classList.toggle("hidden", !pay);
    for (const r of this.rack) r.disabled = !pay;
    this.scene.invalidate();
  }

  log(text, kind = "info") {
    this.journal.prepend(h("li", { style: { color: LOG_COLORS[kind] || COLORS.text } }, text));
  }

  good(text) {
    this.correct++;
    this.feedback.show("✔  " + text, "ok");
    this.log("✔ " + text, "ok");
    this.updateScore();
  }

  bad(text) {
    this.errors++;
    this.ctx.sound.play("error");
    this.feedback.show("✘  " + text, "ko");
    this.log("✘ " + text, "ko");
    this.updateScore();
  }

  updateScore() { this.scoreLbl.textContent = `✔ ${this.correct}   ✘ ${this.errors}`; }

  refreshBets() {
    this.bets = new Map();
    if (this.round) {
      for (const s of this.round.seats) {
        this.bets.set(this.boxOf(s.index), formatEuros(s.hands.reduce((a, x) => a + x.bet, 0)));
      }
    }
    this.scene.invalidate();
  }

  // ----------------------------------------------------- positions
  boxOf(seat) { return this.boxes[seat]; }
  nHands(seat) { return this.round.seats[seat].hands.length; }

  handAnchor(s, hh) {
    const b = this.boxOf(s);
    const off = (hh - (this.nHands(s) - 1) / 2) * 150;
    return add(add(boxPos(b), mul(boxDir(b), 150)), mul(boxTangent(b), off));
  }

  betAnchor(s, hh) {
    const b = this.boxOf(s);
    const n = this.nHands(s);
    const off = n > 1 ? (hh - (n - 1) / 2) * 150 : 0;
    return add(boxPos(b), mul(boxTangent(b), off));
  }

  /** Zone où l'on pose le paiement : à côté de la mise (derrière si main séparée). */
  payAnchor(s, hh) {
    const b = this.boxOf(s);
    if (this.nHands(s) === 1) return add(this.betAnchor(s, hh), mul(boxTangent(b), 72));
    return sub(this.betAnchor(s, hh), mul(boxDir(b), 64));
  }

  cardPos(s, hh, i) { return add(this.handAnchor(s, hh), [i * 24, i * 5]); }
  dealerPos(i) { return [DEALER_CARDS[0] + (i - 1) * 56, DEALER_CARDS[1]]; }

  makeStack(amount, pos, r = 20) {
    const comp = ct.optimalComposition(amount);
    const values = [...comp.entries()].sort((a, b) => b[0] - a[0]).flatMap(([v, k]) => Array(k).fill(v));
    return values.map((v, i) => this.scene.add(chipItem(v, r, { x: pos[0], y: pos[1] - i * 5, z: 20 + i })));
  }

  // =================================================================
  //  Actions principales
  // =================================================================
  mainAction() {
    const handler = {
      idle: () => this.newRound(),
      deal: () => this.doDeal(),
      player_action: () => this.doPlayerAction(),
      collect_bust: () => this.doCollectBust(),
      done: () => this.newRound(),
    }[this.state];
    if (handler) handler();
  }

  // ------------------------------------------------------- nouveau coup
  async newRound() {
    this.state = "busy";
    this.setControls();
    const alive = this.alive();
    if (this.round) {
      await this.clearTable();
      if (!alive()) return;
    }
    await this.startRound(alive);
  }

  async startRound(alive) {
    clear(this.journal);
    this.feedback.clear();
    this.level = this.levelSeg.value;
    this.mode = this.modeSeg.value;
    const rules = this.ctx.rules();
    this.rules = rules;
    this.scene.speed = this.ctx.speed();
    const lv = bj.LEVELS[this.level];
    let n = this.level !== 2 ? lv.players : Number(this.ctx.settings.bj_players ?? 4);
    n = Math.max(1, Math.min(5, n));
    this.correct = this.errors = 0;
    this.payAttempts = 0;
    this.updateScore();
    this.roundNo++;
    this.roundLbl.textContent = `Coup n° ${this.roundNo}  ·  ${lv.name}  ·  ${this.mode === "partie" ? "Partie" : "Situations"}`;
    if (this.mode === "situations") {
      this.round = bj.situationRound(rules, this.level, n, this.rng);
    } else {
      if (!this.shoe || this.shoe.needsShuffle || this.shoeDecks !== rules.decks) {
        this.shoe = new Shoe(rules.decks, this.rng);
        this.shoeDecks = rules.decks;
        this.log(`Carte de coupe : mélange d'un sabot de ${rules.decks} jeux.`, "gold");
        this.discardCount = 0;
        this.discardN = 0;
      }
      this.round = new bj.Round(rules, bj.randomBets(this.level, n, rules, this.rng), this.shoe, this.level, this.rng);
    }
    this.boxes = BOX_FOR_PLAYERS[this.round.seats.length];
    this.occupied = new Map(this.round.seats.map((s) => [this.boxOf(s.index), s.name]));
    this.hands = new Map(this.round.seats.map((s) => [this.key(s.index, 0), newHandView()]));
    this.dealerCards = [];
    this.chrono.reset();
    this.chrono.start();
    this.modeSeg.setEnabled(false);
    this.levelSeg.setEnabled(false);
    // Mises posées par les joueurs
    const anims = [];
    for (const s of this.round.seats) {
      const first = s.hands[0];
      const initial = first.doubled ? first.bet / 2 : first.bet;
      const items = this.makeStack(initial, this.betAnchor(s.index, 0));
      this.hv(s.index, 0).bet = items;
      const d = boxDir(this.boxOf(s.index));
      for (const it of items) {
        const tx = it.x, ty = it.y;
        it.x -= d[0] * 160;
        it.y -= d[1] * 160;
        anims.push(this.scene.animate(it, { x: tx, y: ty }, 420));
      }
    }
    this.refreshBets();
    const bets = this.round.seats
      .map((s) => `${s.name} ${formatEuros(s.hands[0].doubled ? s.hands[0].bet / 2 : s.hands[0].bet)}`).join(", ");
    this.log(`Mises : ${bets}`, "info");
    this.ctx.sound.play("chip");
    await Promise.all(anims);
    if (!alive()) return;
    if (this.mode === "situations") {
      await this.placeSituation(alive);
      return;
    }
    this.state = "deal";
    this.instruction.textContent = "Les jeux sont faits. Distribuez les cartes : une à chaque box de gauche à droite, " +
      "une au croupier, puis la seconde.";
    this.setControls({ main: "Distribuer" });
  }

  // ------------------------------------------------------- distribution
  /** Sort une carte du sabot et l'anime jusqu'à sa place. */
  async dealEvent(ev) {
    let pos, rot = 0, z, store;
    if (ev.target[0] === "dealer") {
      const idx = this.dealerCards.length;
      pos = this.dealerPos(idx);
      z = 30 + idx;
      store = this.dealerCards;
    } else {
      const [, s, hh] = ev.target;
      const view = this.hv(s, hh);
      const idx = view.cards.length;
      rot = this.round.handAt(s, hh).doubled && idx === 2 ? 90 : 0;
      pos = this.cardPos(s, hh, idx);
      z = 30 + idx;
      store = view.cards;
    }
    const it = this.scene.add(cardItem(ev.card, { x: SHOE_POS[0] + 20, y: SHOE_POS[1] - 30, rot: -18, flip: 0, z }));
    store.push(it);
    this.ctx.sound.play("card");
    await this.scene.animate(it, { x: pos[0], y: pos[1], rot, flip: ev.faceUp ? 1 : 0 }, 330);
  }

  async dealAll(events, alive) {
    for (const ev of events) {
      if (!alive()) return false;
      await this.dealEvent(ev);
    }
    return alive();
  }

  async doDeal() {
    this.state = "busy";
    this.setControls();
    this.instruction.textContent = "Distribution en cours…";
    const alive = this.alive();
    if (!(await this.dealAll(this.round.initialDeal(), alive))) return;
    this.good("Distribution effectuée dans l'ordre réglementaire.");
    if (this.round.dealerPeekBlackjack()) {
      this.log("Le croupier vérifie sa carte cachée : blackjack !", "gold");
      if (!(await this.revealHole(alive))) return;
      this.goSettlement();
      return;
    }
    this.announceList = [...this.round.allHands()].map(([s, hh]) => [s, hh]);
    this.nextAnnouncement();
  }

  // --------------------------------------------------------- annonces
  focus(seat, hand = 0) {
    const k = seat === null ? null : this.key(seat, hand);
    for (const [key, view] of this.hands) for (const c of view.cards) c.highlight = key === k;
    this.focusBox = seat === null ? null : this.boxOf(seat);
    this.scene.invalidate();
  }

  nextAnnouncement() {
    if (!this.announceList.length) {
      this.focus(null);
      this.startPlayers();
      return;
    }
    const [s, hh] = this.announceList[0];
    this.focus(s, hh);
    this.state = "announce";
    this.instruction.textContent = `Annoncez la main de ${this.round.seats[s].name} (box ${this.boxOf(s) + 1}).`;
    this.announceTarget = ["seat", s, hh];
    this.afterAnnounce = () => {
      this.announceList.shift();
      this.nextAnnouncement();
    };
    this.setControls({ announce: true });
  }

  async submitAnnouncement() {
    if (this.state !== "announce") return;
    const text = this.answer.value.trim();
    if (!text) return;
    let hand, who;
    if (this.announceTarget[0] === "dealer") {
      hand = this.round.dealer;
      who = "Croupier";
    } else {
      const [, s, hh] = this.announceTarget;
      hand = this.round.handAt(s, hh);
      who = this.round.seats[s].name;
    }
    if (bj.announcementOk(text, hand)) {
      this.good(`${who} : ${hand.label()}.`);
    } else {
      const hint = hand.isSoft && hand.total < 21 && !hand.isBlackjack ? " (l'As compte 1 ou 11)" : "";
      this.bad(`${who} : vous avez annoncé « ${text} », la main vaut ${hand.label()}${hint}.`);
    }
    this.showLabel(this.announceTarget, hand);
    this.state = "busy";
    this.setControls();
    const alive = this.alive();
    await this.scene.wait(350);
    if (alive()) this.afterAnnounce();
  }

  setHandLabel(s, hh, text, color) {
    const view = this.hv(s, hh);
    if (!view.label) view.label = this.scene.add(labelItem({ size: 18, border: COLORS.gold_dark }));
    view.label.set(text, color);
    const b = this.boxOf(s);
    const p = add(sub(this.handAnchor(s, hh), mul(boxTangent(b), 74)), mul(boxDir(b), 22));
    view.label.x = p[0];
    view.label.y = p[1];
    this.scene.invalidate();
  }

  showLabel(target, hand) {
    let color, text;
    if (hand.isBlackjack) [color, text] = ["#B8860B", "Blackjack"];
    else if (hand.isBust) [color, text] = ["#8E1B22", `Crevé ${hand.total}`];
    else [color, text] = ["#0B0F0D", hand.label()];
    if (target[0] === "dealer") {
      if (!this.dealerLabel) this.dealerLabel = this.scene.add(labelItem({ size: 21, border: COLORS.gold }));
      this.dealerLabel.set(text, color);
      const p = add(this.dealerPos(this.dealerCards.length - 1), [92, 0]);
      this.dealerLabel.x = p[0];
      this.dealerLabel.y = p[1];
      this.scene.invalidate();
      return;
    }
    this.setHandLabel(target[1], target[2], text, color);
  }

  // ------------------------------------------------------ jeu des joueurs
  startPlayers() {
    this.round.startPlayers();
    this.nextPlayer();
  }

  bubble(seat, text) {
    let lb = this.bubbles.get(seat);
    if (!lb) {
      lb = this.scene.add(labelItem({ bg: "#F4F1E8", fg: "#1B1406", size: 17, border: COLORS.gold, tail: true, z: 90 }));
      this.bubbles.set(seat, lb);
    }
    lb.set(text || "");
    const p = add(boxPos(this.boxOf(seat)), [0, -100]);
    lb.x = p[0];
    lb.y = p[1];
    this.scene.invalidate();
  }

  nextPlayer() {
    for (const s of this.bubbles.keys()) this.bubble(s, null);
    const hand = this.round.currentHand();
    if (!hand) {
      this.focus(null);
      this.dealerPhase();
      return;
    }
    const [s, hh] = this.round.turn;
    this.decision = this.round.playerDecision();
    const seat = this.round.seats[s];
    this.focus(s, hh);
    this.bubble(s, DECISION_TEXT[this.decision]);
    const part = seat.hands.length > 1 ? ` (main ${hh + 1})` : "";
    this.instruction.textContent =
      `${seat.name}${part}, ${hand.label()} contre ${this.round.upCard.label} : ${DECISION_TEXT[this.decision]}`;
    this.state = "player_action";
    this.setControls({ main: DECISION_BTN[this.decision] });
  }

  async doPlayerAction() {
    const [s, hh] = this.round.turn;
    const decision = this.decision;
    const hand = this.round.handAt(s, hh);
    const name = this.round.seats[s].name;
    this.state = "busy";
    this.setControls();
    const alive = this.alive();
    if (decision === "stand") {
      this.log(`${name} reste à ${hand.total}.`, "info");
      this.round.applyDecision("stand");
      this.nextPlayer();
      return;
    }
    if (decision === "double") {
      const p = add(this.betAnchor(s, hh), mul(boxTangent(this.boxOf(s)), 34));
      this.hv(s, hh).bet.push(...this.makeStack(hand.bet, p));
      this.ctx.sound.play("chip");
      this.log(`${name} double : mise portée à ${formatEuros(hand.bet * 2)}.`, "info");
    }
    if (decision === "split") {
      await this.doSplit(s, hh, alive);
      return;
    }
    const events = this.round.applyDecision(decision);
    this.refreshBets();
    if (!(await this.dealAll(events, alive))) return;
    this.announceAfterCard(s, hh);
  }

  async doSplit(s, hh, alive) {
    const seat = this.round.seats[s];
    const view = this.hv(s, hh);
    const bet = this.round.handAt(s, hh).bet;
    const events = this.round.applyDecision("split");
    this.refreshBets();
    this.log(`${seat.name} sépare sa paire : deux mains de ${formatEuros(bet)}.`, "info");
    const ni = seat.hands.length - 1;
    const nv = newHandView();
    nv.cards.push(view.cards.pop());
    this.hands.set(this.key(s, ni), nv);
    nv.bet = this.makeStack(bet, this.betAnchor(s, 1));
    const anims = [];
    for (const [hi, v] of [[hh, view], [ni, nv]]) {
      v.cards.forEach((c, i) => {
        const p = this.cardPos(s, hi, i);
        anims.push(this.scene.animate(c, { x: p[0], y: p[1] }, 260));
      });
      v.bet.forEach((chip, i) => {
        const p = this.betAnchor(s, hi);
        anims.push(this.scene.animate(chip, { x: p[0], y: p[1] - i * 5 }, 260));
      });
    }
    if (view.label) view.label.set("");
    await Promise.all(anims);
    if (!alive()) return;
    if (!(await this.dealAll(events, alive))) return;
    this.announceAfterCard(s, hh);
  }

  announceAfterCard(s, hh) {
    const seat = this.round.seats[s];
    this.focus(s, hh);
    this.state = "announce";
    this.announceTarget = ["seat", s, hh];
    this.afterAnnounce = () => this.afterPlayerAnnounce(s, hh);
    const part = seat.hands.length > 1 ? ` (main ${hh + 1})` : "";
    this.instruction.textContent = `Annoncez le nouveau total de ${seat.name}${part}.`;
    this.setControls({ announce: true });
  }

  afterPlayerAnnounce(s, hh) {
    const hand = this.round.handAt(s, hh);
    if (hand.isBust) {
      this.state = "collect_bust";
      this.bustTarget = [s, hh];
      this.instruction.textContent =
        `${this.round.seats[s].name} a crevé (${hand.total}). Ramassez immédiatement cartes et mise.`;
      this.setControls({ main: "Ramasser la main crevée" });
    } else {
      this.nextPlayer();
    }
  }

  async doCollectBust() {
    this.state = "busy";
    const [s, hh] = this.bustTarget;
    const hand = this.round.handAt(s, hh);
    hand.collected = true;
    this.setControls();
    this.good(`Mise de ${formatEuros(hand.bet)} ramassée (main crevée).`);
    const alive = this.alive();
    await this.collectHand(s, hh);
    if (alive()) this.nextPlayer();
  }

  // --------------------------------------------------------- croupier
  async revealHole(alive) {
    const events = this.round.startDealer();
    const hole = this.dealerCards.length >= 2 ? this.dealerCards.at(-1) : null;
    if (hole) {
      this.ctx.sound.play("flip");
      await this.scene.animate(hole, { flip: 1 }, 300);
    }
    return this.dealAll(events, alive);
  }

  async dealerPhase() {
    this.state = "busy";
    this.setControls();
    this.instruction.textContent = "Au croupier : complétez votre main.";
    this.log("Tour du croupier.", "gold");
    const alive = this.alive();
    if (!(await this.revealHole(alive))) return;
    this.announceDealer();
  }

  announceDealer() {
    this.state = "announce";
    this.announceTarget = ["dealer"];
    this.afterAnnounce = () => this.dealerAfterAnnounce();
    this.instruction.textContent = "Annoncez le total du croupier.";
    this.setControls({ announce: true });
  }

  dealerAfterAnnounce() {
    const d = this.round.dealer;
    if (d.isBlackjack) {
      this.log("Blackjack du croupier.", "gold");
      this.goSettlement();
    } else if (d.isBust) {
      this.log(`Le croupier crève à ${d.total} : toutes les mains en jeu sont payées.`, "gold");
      this.goSettlement();
    } else if (!this.round.dealerNeedsToPlay()) {
      this.log("Aucune main n'attend le croupier : il ne tire pas.", "info");
      this.goSettlement();
    } else {
      this.state = "dealer_decide";
      this.instruction.textContent = `Croupier : ${d.total}${d.isSoft ? " (souple)" : ""}. Tirer ou rester ?`;
      this.setControls({ dealer: true });
    }
  }

  async dealerChoice(hit) {
    if (this.state !== "dealer_decide") return;
    const d = this.round.dealer;
    const rules = this.round.rules;
    const must = bj.dealerShouldHit(d, rules);
    const rule = rules.dealer_hits_soft17 ? "le croupier tire sur 17 souple" : "le croupier reste sur tous les 17";
    if (hit === must) {
      this.good(`Le croupier ${must ? "tire" : "reste"} à ${d.total}.`);
    } else {
      const why = must ? `à ${d.total}, le croupier doit tirer (il tire jusqu'à 16)`
        : `à ${d.total}, le croupier doit rester (${rule})`;
      this.bad(`Erreur : ${why}.`);
    }
    this.state = "busy";
    this.setControls();
    if (must) {
      const alive = this.alive();
      await this.dealEvent(this.round.dealerHit());
      if (alive()) this.announceDealer();
    } else {
      this.goSettlement();
    }
  }

  // ---------------------------------------------------------- règlement
  goSettlement() {
    this.round.startSettlement();
    if (!this.dealerLabel || !this.dealerLabel.text) this.showLabel(["dealer"], this.round.dealer);
    this.settleList = this.round.settlementOrder();
    this.log("Règlement : de votre droite vers votre gauche.", "gold");
    this.nextSettlement();
  }

  nextSettlement() {
    this.paySpot = null;
    this.scene.invalidate();
    if (!this.settleList.length) {
      this.focus(null);
      this.finishRound();
      return;
    }
    const [s, hh] = this.settleList[0];
    const seat = this.round.seats[s];
    const hand = this.round.handAt(s, hh);
    this.focus(s, hh);
    const part = seat.hands.length > 1 ? ` (main ${hh + 1})` : "";
    const d = this.round.dealer;
    const dealerTxt = d.isBlackjack ? "Blackjack" : d.isBust ? `crevé (${d.total})` : String(d.total);
    const playerTxt = hand.isBlackjack ? "Blackjack" : hand.isBust ? `crevé (${hand.total})` : String(hand.total);
    this.instruction.textContent =
      `${seat.name}${part} — mise ${formatEuros(hand.bet)} : ${playerTxt} contre croupier ${dealerTxt}. Votre décision ?`;
    this.state = "settle";
    this.setControls({ settle: true });
  }

  async settleChoice(choice) {
    if (this.state !== "settle") return;
    const [s, hh] = this.settleList[0];
    const out = this.round.outcome(s, hh);
    const name = this.round.seats[s].name;
    if (choice === out.action) {
      this.good(`${name} : ${bj.SETTLE_LABELS[choice]}. ${out.explanation}`);
    } else {
      this.bad(`${name} : il fallait « ${bj.SETTLE_LABELS[out.action]} », pas « ${bj.SETTLE_LABELS[choice]} ». ${out.explanation}`);
    }
    this.state = "busy";
    this.setControls();
    const alive = this.alive();
    if (out.action === "ramasser") {
      this.round.handAt(s, hh).collected = true;
      await this.collectHand(s, hh);
      if (alive()) this.settled();
    } else if (out.action === "egalite") {
      this.setHandLabel(s, hh, "Égalité", "#2B4A7A");
      await this.scene.wait(350);
      if (alive()) this.settled();
    } else {
      this.startPayment(s, hh, out, choice !== out.action);
    }
  }

  settled() {
    this.settleList.shift();
    this.nextSettlement();
  }

  // ----------------------------------------------------------- paiement
  startPayment(s, hh, out, revealed) {
    this.payTarget = [s, hh];
    this.payOutcome = out;
    this.payAttempts = 0;
    this.state = "pay";
    this.paySpot = this.payAnchor(s, hh);
    const hint = this.helpOn() || revealed ? ` Montant : ${formatEuros(out.gain)}.` : "";
    this.payInstruction = `Payez ${this.round.seats[s].name} : composez le gain avec votre rack ` +
      `(clic ou glisser vers la zone orange).${hint}`;
    this.instruction.textContent = this.payInstruction;
    this.setControls({ pay: true });
  }

  rackPick(value) {
    if (this.state === "pay") this.addPayChip(value, rackPos(value));
  }

  rackDrop(value, x, y) {
    if (this.state !== "pay") return;
    const spot = this.payAnchor(...this.payTarget);
    if (Math.hypot(x - spot[0], y - spot[1]) < 110) this.addPayChip(value, [x, y]);
  }

  addPayChip(value, start) {
    const view = this.hv(...this.payTarget);
    const chip = this.scene.add(chipItem(value, 20, { x: start[0], y: start[1], z: 60 + view.pay.length,
      onClick: (c) => this.removePayChip(c) }));
    view.pay.push(chip);
    this.ctx.sound.play("chip");
    this.relayoutPay(view);
  }

  relayoutPay(view) {
    const spot = this.payAnchor(...this.payTarget);
    [...view.pay].sort((a, b) => b.value - a.value).forEach((c, i) => {
      c.z = 60 + i;
      this.scene.animate(c, { x: spot[0], y: spot[1] - i * 5 }, 160);
    });
  }

  removePayChip(chip) {
    if (this.state !== "pay") return;
    const view = this.hv(...this.payTarget);
    if (!view.pay.includes(chip)) return;
    view.pay = view.pay.filter((c) => c !== chip);
    this.scene.remove(chip);
    this.relayoutPay(view);
  }

  clearPayment() {
    if (this.state !== "pay") return;
    const view = this.hv(...this.payTarget);
    for (const c of view.pay) this.scene.remove(c);
    view.pay = [];
  }

  async validatePayment() {
    if (this.state !== "pay") return;
    const [s, hh] = this.payTarget;
    const view = this.hv(s, hh);
    const out = this.payOutcome;
    const chk = ct.checkPayment(out.gain, view.pay.map((c) => c.value));
    const name = this.round.seats[s].name;
    if (chk.exact) {
      if (chk.adapted) {
        this.good(`Paiement de ${name} : ${chk.message}`);
      } else {
        this.correct++;
        this.updateScore();
        this.feedback.show("⚠  " + chk.message, "warn");
        this.log("⚠ " + chk.message, "warn");
      }
      this.ctx.sound.play("ok");
      this.finishPayment();
      return;
    }
    this.payAttempts++;
    this.bad(`Paiement de ${name} : ${chk.message}`);
    if (this.payAttempts >= 2) {
      this.log("Correction : le paiement exact est posé pour vous.", "warn");
      this.clearPayment();
      for (const [v, k] of chk.optimal) for (let i = 0; i < k; i++) this.addPayChip(v, rackPos(v));
      this.state = "busy";
      this.setControls();
      const alive = this.alive();
      await this.scene.wait(1400);
      if (alive()) this.finishPayment();
    } else {
      this.instruction.textContent = this.payInstruction + " Corrigez votre paiement (cliquez un jeton posé pour le reprendre).";
    }
  }

  async finishPayment() {
    this.state = "paid";
    this.setControls();
    const [s, hh] = this.payTarget;
    const view = this.hv(s, hh);
    for (const c of view.pay) c.onClick = null;
    this.setHandLabel(s, hh, `Payé ${formatEuros(this.payOutcome.gain)}`, "#1F6B3A");
    this.paySpot = null;
    this.scene.invalidate();
    const alive = this.alive();
    await this.scene.wait(300);
    if (alive()) this.settled();
  }

  // ------------------------------------------------------ ramassage
  discardAnim(card) {
    this.discardCount++;
    card.z = 10 + this.discardCount * 0.01;
    return this.scene.animate(card, { x: DISCARD_POS[0], y: DISCARD_POS[1] - Math.min(this.discardCount, 40) * 0.6, rot: 0, flip: 0 }, 420);
  }

  /** Mise vers le rack du croupier, cartes vers la défausse. */
  async collectHand(s, hh) {
    const view = this.hv(s, hh);
    const anims = view.bet.map((chip) => {
      const p = rackPos(chip.value);
      return this.scene.animate(chip, { x: p[0], y: p[1] }, 420, "inOutQuad");
    });
    for (const c of view.cards) anims.push(this.discardAnim(c));
    if (view.label) view.label.set("");
    this.ctx.sound.play("chip");
    await Promise.all(anims);
    for (const chip of view.bet) this.scene.remove(chip);
    view.bet = [];
  }

  // ------------------------------------------------------------ bilan
  finishRound() {
    const duration = this.chrono.stop();
    this.state = "done";
    const lv = bj.LEVELS[this.level];
    const late = lv.time && duration > lv.time;
    const success = this.errors === 0;
    const players = this.round.seats.length;
    const xp = this.ctx.record({ module: "blackjack", exercise: this.mode, level: this.level, duration,
      correct: this.correct, errors: this.errors, success, bestStreak: this.correct,
      targetTime: lv.time || (60 * players) / 2, details: { players } });
    if (success) this.ctx.sound.play("levelup");
    let msg = `Coup terminé en ${fmtTime(duration)} : ${this.correct} action(s) juste(s), ${this.errors} erreur(s). +${xp} XP.`;
    if (late) msg += ` Temps limite dépassé (${lv.time} s).`;
    this.feedback.show(msg, success ? "ok" : "warn");
    this.log(msg, "gold");
    this.instruction.textContent = "Coup terminé. Préparez le coup suivant.";
    this.setControls({ main: "Coup suivant" });
    this.modeSeg.setEnabled(true);
    this.levelSeg.setEnabled(true);
  }

  /** Fin du coup : cartes à la défausse, gains et mises rendus aux joueurs. */
  async clearTable() {
    const anims = [];
    const toRemove = [];
    for (const [k, view] of this.hands) {
      const d = boxDir(this.boxOf(Number(k.split(",")[0])));
      for (const chip of [...view.bet, ...view.pay]) {
        anims.push(this.scene.animate(chip, { x: chip.x - d[0] * 260, y: chip.y - d[1] * 260, alpha: 0 }, 380));
        toRemove.push(chip);
      }
      for (const c of view.cards) anims.push(this.discardAnim(c));
      if (view.label) { view.label.set(""); toRemove.push(view.label); }
    }
    for (const c of this.dealerCards) anims.push(this.discardAnim(c));
    if (this.dealerLabel) { this.dealerLabel.set(""); toRemove.push(this.dealerLabel); }
    for (const lb of this.bubbles.values()) toRemove.push(lb);
    this.dealerLabel = null;
    this.bubbles = new Map();
    this.focusBox = null;
    await Promise.all(anims);
    for (const it of toRemove) this.scene.remove(it);
    // Les cartes rejoignent la pile dessinée de la défausse
    this.scene.clearItems((it) => it.card !== undefined);
    this.hands = new Map();
    this.dealerCards = [];
    this.discardN = this.discardCount;
    this.scene.invalidate();
  }

  // ------------------------------------------------------- situations
  /** Pose un coup déjà joué, puis passe au règlement. */
  async placeSituation(alive) {
    const r = this.round;
    for (const s of r.seats) {
      for (let hh = 0; hh < s.hands.length; hh++) {
        if (!this.hands.has(this.key(s.index, hh))) this.hands.set(this.key(s.index, hh), newHandView());
      }
    }
    const anims = [];
    for (const [k, view] of this.hands) {
      const [s, hh] = k.split(",").map(Number);
      const hand = r.handAt(s, hh);
      if (!view.bet.length) {
        view.bet = this.makeStack(hand.doubled ? hand.bet / 2 : hand.bet, this.betAnchor(s, hh));
      } else {
        const p = this.betAnchor(s, hh);
        view.bet.forEach((chip, i) => { chip.x = p[0]; chip.y = p[1] - i * 5; });
      }
      if (hand.doubled) {
        view.bet.push(...this.makeStack(hand.bet / 2, add(this.betAnchor(s, hh), mul(boxTangent(this.boxOf(s)), 34))));
      }
      hand.cards.forEach((card, i) => {
        const it = this.scene.add(cardItem(card, { x: SHOE_POS[0], y: SHOE_POS[1], z: 30 + i }));
        view.cards.push(it);
        const p = this.cardPos(s, hh, i);
        anims.push(this.scene.animate(it, { x: p[0], y: p[1], rot: hand.doubled && i === 2 ? 90 : 0, flip: 1 }, 450));
      });
      this.showLabel(["seat", s, hh], hand);
    }
    r.dealer.cards.forEach((card, i) => {
      const it = this.scene.add(cardItem(card, { x: SHOE_POS[0], y: SHOE_POS[1], z: 30 + i }));
      this.dealerCards.push(it);
      const p = this.dealerPos(i);
      anims.push(this.scene.animate(it, { x: p[0], y: p[1], flip: 1 }, 450));
    });
    this.ctx.sound.play("card");
    this.showLabel(["dealer"], r.dealer);
    this.refreshBets();
    this.instruction.textContent = "Le coup est joué : à vous de régler la table.";
    await Promise.all(anims);
    if (alive()) this.goSettlement();
  }

  // ---------------------------------------------------------- navigation
  onEnter() {
    document.addEventListener("keydown", this.onKey);
    this.rules = this.ctx.rules();
    this.scene.speed = this.ctx.speed();
    this.scene.invalidate();
    if (this.state === "idle") this.setControls({ main: "Nouveau coup" });
  }

  onLeave() {
    document.removeEventListener("keydown", this.onKey);
    this.tok++;
    this.chrono.reset();
    this.scene.clearItems((it) => !this.rack.includes(it));
    this.round = null;
    this.hands = new Map();
    this.dealerCards = [];
    this.dealerLabel = null;
    this.bubbles = new Map();
    this.discardCount = 0;
    this.discardN = 0;
    this.occupied = new Map();
    this.bets = new Map();
    this.focusBox = null;
    this.paySpot = null;
    this.state = "idle";
    this.modeSeg.setEnabled(true);
    this.levelSeg.setEnabled(true);
    this.instruction.textContent = "Cliquez sur « Nouveau coup » pour ouvrir la table.";
    this.roundLbl.textContent = "Aucun coup en cours";
    this.feedback.clear();
    clear(this.journal);
    this.setControls({ main: "Nouveau coup" });
  }
}
