// Partie classée : 12 questions qui font gagner ou perdre des points de rang (port de ui/ranked_screen.py).
import { h, clear, button, StatTile, Bar, fmtTime, scoreRing, confirmBox } from "../dom.js";
import { ExamScreen } from "./exam.js";
import { badgeCanvas, paintLadder } from "../../draw/badge.js";
import { COLORS } from "../../logic/config.js";
import * as ex from "../../logic/exam.js";
import * as rk from "../../logic/ranked.js";

const RULES_TEXT =
  `${rk.RANKED_QUESTIONS} questions mélangées et chronométrées. Victoire à partir de ${rk.WIN_SCORE} % de bonnes réponses.\n\n` +
  "•  Victoire : +20 à +36 PR (bonus de série de victoires)\n" +
  "•  Défaite : −15 à −30 PR\n" +
  `•  Les ${rk.PLACEMENT_MATCHES} premières parties servent au placement\n` +
  `•  Après une montée de rang : ${rk.SHIELD_MATCHES} parties de protection\n` +
  "•  Plus le rang est haut, plus les questions sont dures et le temps court\n" +
  "•  Abandonner une partie compte comme une défaite";

export class RankedScreen extends ExamScreen {
  get screenTitle() { return "Partie classée"; }
  get screenSubtitle() { return "Gagnez des points de rang, montez de Cuivre à Champion"; }

  constructor(ctx, app) {
    super(ctx, app);
    this.band = rk.BANDS[1];
    this.lastResult = null;
    // Fermer l'onglet pendant une partie compte comme un abandon.
    window.addEventListener("pagehide", () => { if (this.running) this.finish(); });
    this.refreshIntro();
  }

  buildIntro() {
    this.iBadge = h("canvas");
    this.iRank = h("div.title", { style: { textAlign: "center", fontSize: "34px" } });
    this.iBar = new Bar();
    this.iRp = h("div.dim", { style: { textAlign: "center" } });
    this.it = { matches: new StatTile("Parties"), rate: new StatTile("Victoires"), streak: new StatTile("Série en cours"), best: new StatTile("Meilleur rang") };
    this.iBand = h("div.section");
    this.iShield = h("div.dim");
    this.ladder = h("canvas", { style: { width: "100%" } });
    return h("div.panel.gold.col", { style: { flex: 1, gap: "14px" } },
      h("div.row.wrap", { style: { gap: "28px", alignItems: "stretch" } },
        h("div.col", { style: { flex: 2, minWidth: "260px", justifyContent: "center", alignItems: "center" } },
          this.iBadge, this.iRank, h("div", { style: { width: "100%", maxWidth: "420px" } }, this.iBar.el), this.iRp),
        h("div.col", { style: { flex: 3, minWidth: "300px" } },
          h("div", { style: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" } }, Object.values(this.it).map((t) => t.el)),
          h("div", { style: { whiteSpace: "pre-line", lineHeight: 1.55 } }, RULES_TEXT),
          this.iBand, this.iShield, h("div.spacer"),
          button("Lancer une partie classée", "primary big-btn", () => this.start()))),
      h("div.dim", "ÉCHELLE DES RANGS"), this.ladder);
  }

  buildReport() {
    this.rOutcome = h("div.title", { style: { textAlign: "center", fontSize: "40px", letterSpacing: "6px" } });
    this.rDelta = h("div.delta", { style: { textAlign: "center" } });
    this.rBadge = h("canvas");
    this.rRank = h("div.section", { style: { textAlign: "center", fontSize: "26px" } });
    this.rBar = new Bar();
    this.rBar.fill.style.transition = "none";
    this.rRp = h("div.dim", { style: { textAlign: "center", whiteSpace: "pre-line" } });
    this.rXp = h("div.dim", { style: { textAlign: "center" } });
    this.ringBox = h("div");
    this.r = { ok: new StatTile("Bonnes réponses"), time: new StatTile("Temps"), level: new StatTile("Difficulté") };
    this.detail = h("ul.history", { style: { maxHeight: "460px" } });
    return h("div.row", { style: { alignItems: "stretch", flexWrap: "wrap", gap: "16px", flex: 1 } },
      h("div.panel.gold.col", { style: { width: "440px", maxWidth: "100%", alignItems: "stretch" } },
        this.rOutcome, this.rDelta, h("div", { style: { display: "flex", justifyContent: "center" } }, this.rBadge),
        this.rRank, this.rBar.el, this.rRp, this.rXp, h("div.spacer"),
        button("Rejouer une partie classée", "primary big-btn", () => this.start()),
        button("Retour à l'accueil classé", "ghost", () => this.toIntro())),
      h("div.panel.col.grow", { style: { minWidth: "320px" } },
        h("div.row.wrap", this.ringBox, h("div.col.grow", Object.values(this.r).map((t) => t.el))),
        h("div.section", "DÉTAIL DES QUESTIONS"), this.detail));
  }

  refreshIntro() {
    const st = this.ctx.rankedState();
    this.band = rk.bandFor(st.rp, st.placed);
    this.duration = this.band.duration;
    if (!this.running) this.timeLbl.textContent = fmtTime(this.duration).slice(0, 5);
    const rank = st.rank;
    badgeCanvas(210, rank, this.iBadge);
    requestAnimationFrame(() => paintLadder(this.ladder, Math.max(320, this.ladder.parentElement.clientWidth - 34), rank ? rank.tier : -1));
    if (!rank) {
      this.iRank.textContent = "Non classé";
      this.iRank.style.color = "";
      const done = st.placement.length;
      this.iBar.set(done / rk.PLACEMENT_MATCHES);
      this.iRp.textContent = `Placement : ${done} / ${rk.PLACEMENT_MATCHES} parties jouées`;
    } else {
      this.iRank.textContent = rank.label;
      this.iRank.style.color = rank.color;
      this.iBar.set(rank.progress);
      this.iRp.textContent = rank.nextFloor === null ? `${st.rp} PR · rang maximal`
        : `${st.rp - rank.floor} / ${rk.DIVISION_RP} PR vers ${rank.nextLabel}  ·  ${st.rp} PR au total`;
    }
    this.it.matches.set(String(st.matches));
    this.it.rate.set(st.matches ? `${Math.round(st.winRate)} %` : "—");
    this.it.streak.set(String(st.streak));
    this.it.best.set(st.bestRank ? st.bestRank.label : "—");
    this.iBand.textContent = `Difficulté : ${this.band.name}  ·  ${rk.RANKED_QUESTIONS} questions en ${fmtTime(this.band.duration).slice(0, 5)}`;
    this.iShield.textContent = st.shield ? `Protection de rang active : ${st.shield} partie(s)` : "";
  }

  toIntro() {
    this.refreshIntro();
    this.page(0);
  }

  onEnter() {
    super.onEnter();
    if (!this.running && this.pageIndex !== 2) this.toIntro();
  }

  makeQuestions() {
    const st = this.ctx.rankedState();
    this.band = rk.bandFor(st.rp, st.placed);
    this.duration = this.band.duration;
    return ex.buildExam({ rules: this.ctx.rules(), rng: this.rng, plan: rk.RANKED_PLAN, levels: this.band.levels });
  }

  onReport(rep) {
    const [res, xp] = this.ctx.recordRanked(rep.score, rep.total_time, rep.correct, rep.errors + rep.unanswered,
      { band: this.band.name, categories: rep.by_category });
    this.lastResult = res;
    this.rOutcome.textContent = res.won ? "VICTOIRE" : "DÉFAITE";
    this.rOutcome.style.color = res.won ? COLORS.ok : COLORS.ko;
    const st = this.ctx.rankedState();
    const rank = res.new_rank;
    let start, end;
    const smallDelta = (text) => {
      this.rDelta.textContent = text;
      this.rDelta.style.fontSize = "26px";
      this.rDelta.style.color = COLORS.gold_light;
    };
    if (!st.placed) {
      smallDelta(`Placement ${res.placement_count} / ${rk.PLACEMENT_MATCHES}`);
      this.rRank.textContent = "Non classé";
      this.rRank.style.color = "";
      this.rRp.textContent = `Encore ${rk.PLACEMENT_MATCHES - res.placement_count} partie(s) avant de connaître votre rang.`;
      start = (res.placement_count - 1) / rk.PLACEMENT_MATCHES;
      end = res.placement_count / rk.PLACEMENT_MATCHES;
    } else if (res.placement_done) {
      smallDelta("Placement terminé");
      const avg = st.placement.reduce((a, b) => a + b, 0) / st.placement.length;
      this.rRp.textContent = `Score moyen de placement : ${Math.round(avg)} / 100 · ${st.rp} PR`;
      start = 0;
      end = rank.progress;
    } else {
      this.rDelta.textContent = `${res.delta >= 0 ? "+" : "−"}${Math.abs(res.delta)} PR`;
      this.rDelta.style.fontSize = "46px";
      this.rDelta.style.color = res.delta >= 0 ? COLORS.ok : COLORS.ko;
      end = rank.progress;
      start = res.promoted ? 0 : res.demoted ? 1 : res.old_rank.progress;
      const extra = [];
      if (res.promoted) extra.push(`Promotion : ${res.old_rank.label} → ${rank.label}`);
      if (res.demoted) extra.push(`Rétrogradation : ${res.old_rank.label} → ${rank.label}`);
      if (res.shielded) extra.push("La protection de rang vous a évité de descendre.");
      extra.push(rank.nextFloor !== null ? `${st.rp - rank.floor} / ${rk.DIVISION_RP} PR vers ${rank.nextLabel}` : `${st.rp} PR · rang maximal`);
      this.rRp.textContent = extra.join("\n");
    }
    if (rank) {
      this.rRank.textContent = rank.label;
      this.rRank.style.color = rank.color;
    }
    badgeCanvas(170, rank, this.rBadge);
    this.animateBar(start, end);
    this.rXp.textContent = `Score ${rep.score} / 100  ·  +${xp} XP`;
    clear(this.ringBox, scoreRing(rep.score, 170, res.won ? COLORS.ok : COLORS.ko));
    this.r.ok.set(`${rep.correct} / ${this.questions.length}`);
    this.r.time.set(fmtTime(rep.total_time));
    this.r.level.set(this.band.name);
    this.fillDetail(this.detail);
  }

  animateBar(start, end) {
    cancelAnimationFrame(this.barRaf);
    const t0 = performance.now();
    const step = (now) => {
      const t = Math.min(1, (now - t0) / 1400);
      const e = 1 - Math.pow(1 - t, 3);
      this.rBar.set(start + (end - start) * e);
      if (t < 1) this.barRaf = requestAnimationFrame(step);
    };
    this.barRaf = requestAnimationFrame(step);
  }

  /** Retour au menu pendant une partie : confirmation, puis abandon (défaite). */
  async canLeave() {
    if (!this.running) return true;
    const ok = await confirmBox("Abandonner la partie ?",
      "Quitter maintenant compte comme une défaite en classé. Voulez-vous vraiment abandonner ?",
      "Abandonner", "Continuer la partie", true);
    if (ok && this.running) this.finish();
    return false;
  }

  onLeave() {
    if (this.running) this.finish();
    cancelAnimationFrame(this.barRaf);
    super.onLeave();
  }
}
