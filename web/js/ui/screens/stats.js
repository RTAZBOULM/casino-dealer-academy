// Statistiques et progression : chiffres, courbes, historique, tableaux (port de ui/statistics_screen.py).
import { h, clear, Segmented, StatTile, screenHeader, fmtTime, dataTable } from "../dom.js";
import { COLORS, MODULES } from "../../logic/config.js";
import { EXERCISES } from "../../logic/card_training.js";
import { gradeFor } from "../../logic/progression.js";
import { setupCanvas, rgba, BODY_FONT } from "../../draw/color.js";

const SHORT = { mental: "Calcul", blackjack: "Blackjack", chips: "Jetons", multiplication: "Tables",
  cards: "Cartes", exam: "Examen", ranked: "Classé" };

function lineChart(canvas, width, title, color, unit, values, yMax = null) {
  const H = 220;
  const ctx = setupCanvas(canvas, width, H);
  ctx.clearRect(0, 0, width, H);
  const r = { x: 46, y: 30, w: width - 60, h: H - 56 };
  ctx.font = `13px ${BODY_FONT}`;
  ctx.fillStyle = COLORS.gold_light;
  ctx.textAlign = "left";
  ctx.textBaseline = "top";
  ctx.fillText(title, 8, 6);
  const top = yMax || (values.length ? Math.max(...values) * 1.15 : 1) || 1;
  ctx.font = `11px ${BODY_FONT}`;
  for (let i = 0; i < 5; i++) {
    const y = r.y + r.h - (i * r.h) / 4;
    ctx.save();
    ctx.setLineDash([4, 4]);
    ctx.strokeStyle = COLORS.border;
    ctx.beginPath(); ctx.moveTo(r.x, y); ctx.lineTo(r.x + r.w, y); ctx.stroke();
    ctx.restore();
    ctx.fillStyle = COLORS.text_dim;
    ctx.textAlign = "right";
    ctx.textBaseline = "middle";
    ctx.fillText(`${Math.round((top * i) / 4)}${unit}`, 40, y);
  }
  ctx.textAlign = "center";
  if (!values.length) {
    ctx.fillStyle = COLORS.text_dim;
    ctx.fillText("Pas encore de données", r.x + r.w / 2, r.y + r.h / 2);
    return;
  }
  const n = values.length;
  const pts = values.map((v, i) => [n > 1 ? r.x + (i / (n - 1)) * r.w : r.x + r.w / 2, r.y + r.h - (Math.min(v, top) / top) * r.h]);
  ctx.beginPath();
  ctx.moveTo(pts[0][0], r.y + r.h);
  for (const [x, y] of pts) ctx.lineTo(x, y);
  ctx.lineTo(pts.at(-1)[0], r.y + r.h);
  ctx.closePath();
  ctx.fillStyle = rgba(color, 40 / 255);
  ctx.fill();
  ctx.beginPath();
  pts.forEach(([x, y], i) => (i ? ctx.lineTo(x, y) : ctx.moveTo(x, y)));
  ctx.strokeStyle = color;
  ctx.lineWidth = 2.5;
  ctx.stroke();
  ctx.fillStyle = color;
  for (const [x, y] of pts) { ctx.beginPath(); ctx.arc(x, y, 3.5, 0, Math.PI * 2); ctx.fill(); }
  ctx.fillStyle = COLORS.text_dim;
  ctx.textBaseline = "top";
  ctx.fillText(`${n} derniers essais (du plus ancien au plus récent)`, r.x + r.w / 2, r.y + r.h + 6);
}

export class StatisticsScreen {
  constructor(ctx, app) {
    this.ctx = ctx;
    this.t = { grade: new StatTile("Grade"), xp: new StatTile("Expérience"), tries: new StatTile("Essais"),
      rate: new StatTile("Taux de réussite"), days: new StatTile("Jours d'affilée"), best: new StatTile("Record exercice 3") };
    this.filter = new Segmented([["all", "Tous"], ...Object.keys(MODULES).map((k) => [k, SHORT[k]])], "all", () => this.refresh());
    this.accCanvas = h("canvas");
    this.timeCanvas = h("canvas");
    this.chartsRow = h("div", { style: { display: "grid", gridTemplateColumns: "repeat(auto-fit, minmax(300px, 1fr))", gap: "10px" } },
      h("div", this.accCanvas), h("div", this.timeCanvas));
    this.historyBox = h("div.scroll", { style: { maxHeight: "460px" } });
    this.byModuleBox = h("div");
    this.perfEx = "ex1";
    this.perfBox = h("div.scroll", { style: { maxHeight: "430px" } });
    this.perfTabs = new Segmented(Object.keys(EXERCISES).map((k) => [k, k.replace("ex", "Ex. ")]), "ex1", (v) => { this.perfEx = v; this.refreshPerf(); });
    this.el = h("div.screen",
      screenHeader("Statistiques et progression", "Mesurez votre exactitude, votre vitesse et votre régularité", () => app.back()),
      h("div.tiles", Object.values(this.t).map((x) => x.el)),
      h("div.row", { style: { alignItems: "flex-start", flexWrap: "wrap", gap: "14px" } },
        h("div.panel.col.grow", { style: { minWidth: "320px" } }, this.filter.el, this.chartsRow,
          h("div.section", "HISTORIQUE"), this.historyBox),
        h("div.panel.col", { style: { width: "360px", maxWidth: "100%" } },
          h("div.section", "PAR MODULE"), this.byModuleBox,
          h("div.section", "TABLEAUX DES ESSAIS (CARTES)"), this.perfTabs.el, this.perfBox)));
    this.onResize = () => this.drawCharts();
  }

  onEnter() {
    window.addEventListener("resize", this.onResize);
    this.refresh();
  }
  onLeave() { window.removeEventListener("resize", this.onResize); }

  drawCharts() {
    const w = Math.max(280, (this.accCanvas.parentElement.clientWidth || 400) - 4);
    lineChart(this.accCanvas, w, "Exactitude par essai", COLORS.gold, " %", this.acc || [], 100);
    lineChart(this.timeCanvas, Math.max(280, (this.timeCanvas.parentElement.clientWidth || 400) - 4), "Durée par essai", COLORS.orange, " s", this.times || []);
  }

  refresh() {
    const db = this.ctx.db;
    const s = db.summary();
    this.t.grade.set(gradeFor(s.xp).name);
    this.t.xp.set(String(s.xp));
    this.t.tries.set(String(s.attempts));
    this.t.rate.set(s.attempts ? `${Math.round(s.rate)} %` : "—");
    this.t.days.set(String(this.ctx.daysStreak()));
    const best = db.attempts({ module: "cards", exercise: "ex3" }).filter((a) => a.success).map((a) => a.duration);
    this.t.best.set(best.length ? fmtTime(Math.min(...best)) : "—");

    const mod = this.filter.value;
    const rows = db.attempts({ module: mod === "all" ? null : mod, limit: 300 });
    const recent = rows.slice(0, 30).reverse();
    this.acc = recent.map((r) => (r.correct + r.errors ? (100 * r.correct) / (r.correct + r.errors) : 0));
    this.times = recent.map((r) => r.duration);
    requestAnimationFrame(() => this.drawCharts());

    clear(this.historyBox, rows.length ? dataTable(
      [["Date", ""], ["Module", ""], ["Exercice", ""], ["Niveau", "n"], ["Temps", "n"], ["Score", "n"], ["Résultat", ""], ["XP", "n"]],
      rows.map((r) => [r.created_at.replace("T", " ").slice(0, 16), MODULES[r.module] ?? r.module, r.exercise, r.level,
        fmtTime(r.duration), `${r.correct}/${r.correct + r.errors}`,
        h(`b.${r.success ? "ok" : "ko"}`, r.success ? "OK" : "KO"), `+${r.xp}`])) : h("div.dim", "Aucun essai enregistré pour l'instant."));

    clear(this.byModuleBox, dataTable([["Module", ""], ["Essais", "n"], ["Taux", "n"], ["XP", "n"]],
      Object.entries(MODULES).map(([key, name]) => {
        const rs = db.attempts({ module: key });
        const c = rs.reduce((a, r) => a + r.correct, 0), e = rs.reduce((a, r) => a + r.errors, 0);
        return [name, rs.length, c + e ? `${Math.round((100 * c) / (c + e))} %` : "—", rs.reduce((a, r) => a + r.xp, 0)];
      })));
    this.refreshPerf();
  }

  refreshPerf() {
    const rows = this.ctx.db.attempts({ module: "cards", exercise: this.perfEx, newestFirst: false }).slice(-25);
    const cells = Array.from({ length: 25 }, (_, i) => {
      const a = rows[i];
      return [String(i + 1).padStart(2, "0"), a ? fmtTime(a.duration) : "", a ? h(`b.${a.success ? "ok" : "ko"}`, a.success ? "OK" : "KO") : ""];
    });
    clear(this.perfBox, dataTable([["Essai", ""], ["Temps", "n"], ["OK/KO", ""]], cells));
  }
}
