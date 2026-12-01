// Écran d'accueil : modules et profil de l'apprenti (port de ui/main_menu.py).
import { h, clear, Bar, StatTile, fmtTime } from "../dom.js";
import { APP_NAME, APP_SLOGAN, COLORS, CHIP_BY_VALUE } from "../../logic/config.js";
import { Card } from "../../logic/cards.js";
import { gradeFor, objectives } from "../../logic/progression.js";
import { DIVISION_RP, PLACEMENT_MATCHES } from "../../logic/ranked.js";
import { paintCard, drawSuit } from "../../draw/cards.js";
import { paintChip } from "../../draw/chips.js";
import { paintRankBadge, badgeCanvas } from "../../draw/badge.js";
import { setupCanvas, font, NUM_FONT, TITLE_FONT, roundRect } from "../../draw/color.js";

const TILES = [
  ["ranked", "★", "Partie classée", "Gagnez des points de rang, de Cuivre à Champion."],
  ["mental", "01", "Calcul mental", "Additions, soustractions et paiements en euros, chronométrés."],
  ["blackjack", "02", "Simulateur blackjack", "Tenez la table : distribuez, annoncez, ramassez et payez."],
  ["chips", "03", "Distribution des jetons", "Composez et décomposez des montants avec le rack."],
  ["multiplication", "04", "Tables de multiplication", "x5, x8, x11, x17, x35 et paiements de roulette."],
  ["cards", "05", "Exercices avec les cartes", "36 cartes de l'As au 9 : 0 → 180 → 0."],
  ["exam", "06", "Mode examen", "25 questions mélangées en 12 minutes, note sur 100."],
  ["stats", "07", "Statistiques et progression", "Historique, courbes et tableaux de vos essais."],
  ["settings", "", "Réglages", "Règles de paiement du blackjack, son, animations."],
];

function emblem(size = 70) {
  const c = document.createElement("canvas");
  c.className = "emblem";
  const ctx = setupCanvas(c, size, size);
  const r = size / 2 - 5;
  const cx = size / 2, cy = size / 2;
  paintChip(ctx, cx, cy, r, { color: "#141414", accent: COLORS.gold, text: COLORS.gold_light, label: "" });
  drawSuit(ctx, cx, cy - r * 0.08, r * 0.55, "♠", COLORS.gold);
  ctx.fillStyle = COLORS.gold_light;
  ctx.font = font(r * 0.24, TITLE_FONT);
  ctx.textAlign = "center";
  ctx.textBaseline = "middle";
  ctx.fillText("CDA", cx, cy + r * 0.38);
  return c;
}

/** Illustration d'une tuile (port de ModuleTile._paint_icon). */
function paintIcon(ctx, key, w, hgt, rank) {
  const cx = w / 2, cy = hgt / 2, hh = hgt;
  if (key === "ranked") {
    const side = Math.min(hh * 1.15, w);
    paintRankBadge(ctx, cx - side / 2, cy - side / 2, side, rank);
  } else if (key === "blackjack") {
    const cw = hh * 0.62, ch = hh * 0.88;
    paintCard(ctx, cx - cw * 0.3, cy, cw, ch, new Card(1, "♠"), { rotation: -10 * Math.PI / 180 });
    paintCard(ctx, cx + cw * 0.3, cy, cw, ch, new Card(13, "♥"), { rotation: 8 * Math.PI / 180 });
  } else if (key === "cards") {
    const cw = hh * 0.58, ch = hh * 0.84;
    [new Card(3, "♦"), new Card(7, "♣"), new Card(9, "♥")].forEach((card, i) => {
      paintCard(ctx, cx + (i - 1) * cw * 0.45, cy + Math.abs(i - 1) * 4, cw, ch, card,
        { rotation: ((i - 1) * 14 * Math.PI) / 180 });
    });
  } else if (key === "chips") {
    [500, 2500, 10000].forEach((v, i) => {
      for (let j = 0; j < 3 - Math.abs(i - 1); j++) {
        paintChip(ctx, cx + (i - 1) * hh * 0.52, cy + hh * 0.18 - j * hh * 0.1, hh * 0.27, CHIP_BY_VALUE[v], { shadow: j === 0 });
      }
    });
  } else if (key === "settings") {
    ctx.save();
    ctx.translate(cx, cy);
    ctx.fillStyle = COLORS.gold_dark;
    for (let i = 0; i < 8; i++) {
      ctx.save();
      ctx.rotate((i * Math.PI) / 4);
      roundRect(ctx, -hh * 0.08, -hh * 0.42, hh * 0.16, hh * 0.2, 3);
      ctx.fill();
      ctx.restore();
    }
    ctx.fillStyle = COLORS.gold;
    ctx.beginPath(); ctx.arc(0, 0, hh * 0.3, 0, Math.PI * 2); ctx.fill();
    ctx.fillStyle = "#18201C";
    ctx.beginPath(); ctx.arc(0, 0, hh * 0.12, 0, Math.PI * 2); ctx.fill();
    ctx.restore();
  } else if (key === "stats") {
    const bars = [0.35, 0.55, 0.45, 0.75, 0.9];
    const bw = hh * 0.16;
    const x0 = cx - bars.length * bw * 0.8;
    const bottom = hgt - 2;
    bars.forEach((v, i) => {
      const g = ctx.createLinearGradient(0, bottom - v * hh * 0.9, 0, bottom);
      g.addColorStop(0, COLORS.gold_light);
      g.addColorStop(1, COLORS.gold_dark);
      ctx.fillStyle = g;
      roundRect(ctx, x0 + i * bw * 1.6, bottom - v * hh * 0.9, bw, v * hh * 0.9, 3);
      ctx.fill();
    });
    ctx.beginPath();
    bars.forEach((v, i) => {
      const px = x0 + i * bw * 1.6 + bw / 2, py = bottom - v * hh * 0.9 - 8;
      if (i === 0) ctx.moveTo(px, py); else ctx.lineTo(px, py);
    });
    ctx.strokeStyle = COLORS.orange;
    ctx.lineWidth = 2.5;
    ctx.stroke();
  } else if (key === "exam") {
    const bottom = hgt - 2;
    ctx.fillStyle = "#8E1B22";
    ctx.beginPath();
    ctx.moveTo(cx - hh * 0.2, cy);
    ctx.lineTo(cx - hh * 0.3, bottom);
    ctx.lineTo(cx - hh * 0.15, bottom - hh * 0.1);
    ctx.lineTo(cx, bottom);
    ctx.lineTo(cx + hh * 0.15, bottom - hh * 0.1);
    ctx.lineTo(cx + hh * 0.3, bottom);
    ctx.lineTo(cx + hh * 0.2, cy);
    ctx.fill();
    paintChip(ctx, cx, cy - hh * 0.08, hh * 0.36, { label: "100", color: "#C9A227", accent: "#FFF3C4", text: "#3A2A05" });
  } else {
    const text = key === "mental" ? "+ −" : "× 35";
    ctx.font = font(hh * 0.62, NUM_FONT);
    ctx.textAlign = "center";
    ctx.textBaseline = "middle";
    ctx.fillStyle = "rgba(0,0,0,0.47)";
    ctx.fillText(text, cx + 2, cy + 3);
    const g = ctx.createLinearGradient(0, 0, 0, hgt);
    g.addColorStop(0, COLORS.gold_light);
    g.addColorStop(1, COLORS.gold_dark);
    ctx.fillStyle = g;
    ctx.fillText(text, cx, cy);
  }
}

export class MainMenu {
  constructor(ctx, app) {
    this.ctx = ctx;
    this.app = app;
    ctx.on("xp_changed", () => this.refresh());

    this.rankHead = h("div.section", { style: { margin: 0 } });
    this.gradeHead = h("div.dim");
    this.headBadge = h("canvas");
    const head = h("div.menu-head",
      emblem(),
      h("div.grow",
        h("h1.title", APP_NAME),
        h("div", { style: { fontFamily: "var(--title-font)", fontStyle: "italic", color: COLORS.orange } }, `« ${APP_SLOGAN} »`)),
      h("div.rank-box", this.rankHead, this.gradeHead),
      this.headBadge);

    this.tileIcons = {};
    const grid = h("div.tiles-grid");
    for (const [key, num, title, desc] of TILES) {
      const icon = h("canvas");
      this.tileIcons[key] = icon;
      grid.append(h(`button.tile${key === "ranked" ? ".featured" : ""}`, {
        type: "button", title: desc, onclick: () => app.go(key) },
        h("div.row", icon, h("div.spacer"), num ? h("span.num", { style: { color: COLORS.orange, fontWeight: "bold" } }, num) : null),
        h("div.name", title), h("div.desc", desc)));
    }

    this.gradeLbl = h("div.section", { style: { fontSize: "25px" } });
    this.xpBar = new Bar();
    this.xpLbl = h("div.dim");
    this.profBadge = h("canvas");
    this.rankLbl = h("div.section", { style: { fontSize: "20px", margin: 0 } });
    this.rankBar = new Bar("thin");
    this.rankInfo = h("div.dim");
    this.t = {
      success: new StatTile("Exercices réussis"), rate: new StatTile("Taux de réussite"),
      best: new StatTile("Meilleur temps (cartes)"), xp: new StatTile("Expérience"),
      days: new StatTile("Jours d'affilée"), tries: new StatTile("Essais"),
    };
    this.objList = h("ul.objectives");
    const prof = h("div.panel.gold.col",
      h("div.dim", "PROFIL DE L'APPRENTI"), this.gradeLbl, this.xpBar.el, this.xpLbl,
      h("div.dim", { style: { marginTop: "6px" } }, "RANG CLASSÉ"),
      h("div.row", this.profBadge, h("div.col.grow", { style: { gap: "4px" } }, this.rankLbl, this.rankBar.el, this.rankInfo)),
      h("div", { style: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" } }, Object.values(this.t).map((x) => x.el)),
      h("div.dim", { style: { marginTop: "6px" } }, "OBJECTIFS DE FORMATION"), this.objList);

    this.el = h("div.screen",
      head,
      h("div", { style: { height: "1px", background: `linear-gradient(90deg, transparent, ${COLORS.gold_dark} 20%, ${COLORS.gold_dark} 80%, transparent)` } }),
      h("div.menu-body", grid, prof));
    this.refresh();
  }

  onEnter() { this.refresh(); }

  refresh() {
    const db = this.ctx.db;
    const s = db.summary();
    const g = gradeFor(s.xp);
    this.gradeLbl.textContent = g.name;
    this.gradeHead.textContent = `${g.name} · ${s.xp} XP`;
    this.xpBar.set(g.progress);
    this.xpLbl.textContent = g.nextFloor !== null
      ? `${s.xp} XP — encore ${g.nextFloor - s.xp} XP pour « ${g.nextName} »`
      : `${s.xp} XP — grade maximal atteint`;
    this.t.success.set(String(s.successes));
    this.t.rate.set(s.attempts ? `${Math.round(s.rate)} %` : "—");
    this.t.best.set(s.best_time ? fmtTime(s.best_time) : "—");
    this.t.xp.set(String(s.xp));
    this.t.days.set(String(this.ctx.daysStreak()));
    this.t.tries.set(String(s.attempts));
    clear(this.objList, objectives(db).map(([text, done]) => h(`li${done ? ".done" : ""}`, text)));
    this.refreshRank();
  }

  refreshRank() {
    const st = this.ctx.rankedState();
    const rank = st.rank;
    badgeCanvas(78, rank, this.headBadge);
    badgeCanvas(58, rank, this.profBadge);
    for (const [key, cv] of Object.entries(this.tileIcons)) {
      const w = 150, hh = 82;
      const ctx = setupCanvas(cv, w, hh);
      ctx.clearRect(0, 0, w, hh);
      paintIcon(ctx, key, w, hh, rank);
    }
    if (!rank) {
      const n = st.placement.length;
      this.rankHead.textContent = "Non classé";
      this.rankHead.style.color = "";
      this.rankLbl.textContent = "Non classé";
      this.rankLbl.style.color = "";
      this.rankBar.set(n / PLACEMENT_MATCHES);
      this.rankInfo.textContent = `Placement ${n} / ${PLACEMENT_MATCHES}`;
      return;
    }
    this.rankHead.textContent = `${rank.label}  ·  ${st.rp} PR`;
    this.rankHead.style.color = rank.color;
    this.rankLbl.textContent = rank.label;
    this.rankLbl.style.color = rank.color;
    this.rankBar.set(rank.progress);
    this.rankInfo.textContent = rank.nextFloor === null
      ? `${st.rp} PR · rang maximal`
      : `${st.rp - rank.floor} / ${DIVISION_RP} PR vers ${rank.nextLabel}`;
  }
}
