// Mode examen : 25 questions mélangées en 12 minutes, puis bilan (port de ui/exam_screen.py).
import { h, clear, button, StatTile, Bar, screenHeader, fmtTime, scoreRing } from "../dom.js";
import { CardView } from "../cardview.js";
import { ChipTable, paintChipPiles } from "../chiptable.js";
import { Rng } from "../../core/rng.js";
import { formatEuros } from "../../core/num.js";
import { COLORS } from "../../logic/config.js";
import * as ex from "../../logic/exam.js";

export const VERDICT_COLORS = { "Maîtrisé": COLORS.ok, "En progression": COLORS.orange, "Insuffisant": COLORS.ko };

export class ExamScreen {
  get screenTitle() { return "Mode examen"; }
  get screenSubtitle() { return "Examen de fin de formation : 25 questions, 12 minutes"; }

  constructor(ctx, app) {
    this.ctx = ctx;
    this.app = app;
    this.rng = new Rng();
    this.running = false;
    this.duration = ex.DURATION;
    this.timeLbl = h("div.chrono", { style: { color: COLORS.orange } }, fmtTime(this.duration).slice(0, 5));
    this.introPage = this.buildIntro();
    this.questionPage = this.buildQuestionPage();
    this.reportPage = this.buildReport();
    this.el = h("div.screen",
      screenHeader(this.screenTitle, this.screenSubtitle, () => app.back(), this.timeLbl),
      this.introPage, this.questionPage, this.reportPage);
    this.page(0);
  }

  page(i) {
    this.pageIndex = i;
    this.introPage.classList.toggle("hidden", i !== 0);
    this.questionPage.classList.toggle("hidden", i !== 1);
    this.reportPage.classList.toggle("hidden", i !== 2);
  }

  // ------------------------------------------------------------ pages
  buildIntro() {
    return h("div.panel.gold.stage", { style: { flex: 1 } },
      h("h2.title", { style: { textAlign: "center" } }, "EXAMEN DE CROUPIER"),
      h("div.dim", { style: { maxWidth: "720px", textAlign: "center", whiteSpace: "pre-line", lineHeight: 1.6, fontSize: "16px" } },
        "25 questions tirées au sort, à traiter en 12 minutes :\n\n" +
        "• calcul mental  • addition et soustraction de cartes  • tables de multiplication\n" +
        "• paiements de la roulette  • paiements du blackjack  • composition de jetons\n" +
        "• gestion de plusieurs joueurs\n\n" +
        "Aucune correction pendant l'épreuve : le bilan détaillé s'affiche à la fin.\n" +
        "Note sur 100 : moins de 50 = Insuffisant, 50 à 79 = En progression, 80 et plus = Maîtrisé."),
      button("Commencer l'examen", "primary big-btn", () => this.start()));
  }

  buildQuestionPage() {
    this.progressLbl = h("div.section", { style: { margin: 0 } });
    this.catLbl = h("div.dim");
    this.globalBar = new Bar("thin countdown");
    this.prompt = h("div.question", { style: { minHeight: "90px" } });
    this.cardView = new CardView(560, 300);
    this.pileCanvas = h("canvas", { style: { maxWidth: "100%", height: "auto" } });
    this.table = new ChipTable(this.ctx.sound);
    this.content = {
      none: h("div"),
      cards: this.cardView.el,
      stack: h("div", { style: { display: "flex", justifyContent: "center" } }, this.pileCanvas),
      chips: h("div", { style: { maxWidth: "900px", width: "100%", margin: "0 auto" } }, this.table.el),
    };
    this.answer = h("input.answer", { type: "text", inputmode: "decimal", autocomplete: "off", placeholder: "Votre réponse",
      onkeydown: (e) => { if (e.key === "Enter") this.submit(); } });
    this.okBtn = button("Valider ⏎", "primary big-btn", () => this.submit());
    this.skipBtn = button("Passer", "ghost", () => this.skip());
    this.onKey = (e) => {
      if (e.key === "Enter" && this.running && this.currentKind === "chips" && e.target.tagName !== "BUTTON") {
        e.preventDefault();
        this.submit();
      }
    };
    return h("div.panel.gold.col", { style: { flex: 1, gap: "12px" } },
      h("div.row", this.progressLbl, h("div.spacer"), this.catLbl),
      this.globalBar.el, this.prompt, ...Object.values(this.content),
      h("div.row.center.wrap", this.answer, this.okBtn, this.skipBtn));
  }

  buildReport() {
    this.ringBox = h("div", { style: { display: "flex", justifyContent: "center" } });
    this.verdict = h("div.title", { style: { textAlign: "center" } });
    this.r = { time: new StatTile("Temps total"), ok: new StatTile("Bonnes réponses"), err: new StatTile("Erreurs"), avg: new StatTile("Temps moyen") };
    this.rXp = h("div.dim", { style: { textAlign: "center" } });
    this.strengths = h("div.ok", { style: { whiteSpace: "pre-line" } });
    this.weak = h("div.orange-text", { style: { whiteSpace: "pre-line" } });
    this.detail = h("ul.history", { style: { maxHeight: "460px" } });
    return h("div.row", { style: { alignItems: "stretch", flexWrap: "wrap", gap: "16px", flex: 1 } },
      h("div.panel.gold.col", { style: { width: "420px", maxWidth: "100%" } },
        h("div.section", "BILAN DE L'EXAMEN"), this.ringBox, this.verdict,
        h("div", { style: { display: "grid", gridTemplateColumns: "1fr 1fr", gap: "8px" } }, Object.values(this.r).map((t) => t.el)),
        this.rXp, h("div.spacer"), button("Repasser l'examen", "primary", () => this.start())),
      h("div.panel.col.grow", { style: { minWidth: "320px" } },
        h("div.section", "POINTS FORTS"), this.strengths,
        h("div.section", "POINTS À AMÉLIORER"), this.weak,
        h("div.section", "DÉTAIL DES QUESTIONS"), this.detail));
  }

  // ------------------------------------------------------------------
  makeQuestions() { return ex.buildExam({ rules: this.ctx.rules(), rng: this.rng }); }

  onEnter() { document.addEventListener("keydown", this.onKey); }

  start() {
    this.questions = this.makeQuestions();
    this.records = [];
    this.given = [];
    this.idx = 0;
    this.t0 = performance.now();
    this.running = true;
    clearInterval(this.timer);
    this.timer = setInterval(() => this.tick(), 100);
    this.page(1);
    this.show();
  }

  remaining() { return this.duration - (performance.now() - this.t0) / 1000; }

  tick() {
    const left = this.remaining();
    this.timeLbl.textContent = fmtTime(Math.max(0, left)).slice(0, 5);
    this.globalBar.set(left / this.duration);
    if (left <= 0) this.finish();
  }

  show() {
    const q = this.questions[this.idx];
    this.qStart = performance.now();
    this.progressLbl.textContent = `Question ${this.idx + 1} / ${this.questions.length}`;
    this.catLbl.textContent = ex.CATEGORY_NAMES[q.category];
    this.prompt.textContent = q.prompt;
    this.prompt.classList.toggle("long", q.prompt.length >= 30);
    const kind = q.extra.type || "number";
    this.currentKind = kind;
    for (const [k, el] of Object.entries(this.content)) el.classList.toggle("hidden", k !== kind);
    this.answer.value = "";
    this.answer.classList.toggle("hidden", kind === "chips");
    this.answer.disabled = false;
    this.okBtn.disabled = false;
    clearInterval(this.flash);
    if (kind === "cards") {
      this.flashCards = [...q.extra.cards];
      this.cardView.pile = 0;
      this.cardView.remaining = this.flashCards.length;
      this.cardView.showCard(null, false);
      this.answer.disabled = true;
      this.okBtn.disabled = true;
      this.flash = setInterval(() => this.flashNext(), 1100);
      this.flashNext();
    } else if (kind === "stack") {
      paintChipPiles(this.pileCanvas, q.extra.stack);
    } else if (kind === "chips") {
      this.table.clear();
      this.table.setInteractive(true);
    }
    if (!this.answer.disabled && kind !== "chips") this.answer.focus();
  }

  flashNext() {
    if (!this.flashCards.length) {
      clearInterval(this.flash);
      this.cardView.showCard(null, false);
      this.answer.disabled = false;
      this.okBtn.disabled = false;
      this.answer.focus();
      this.qStart = performance.now();
      return;
    }
    const card = this.flashCards.shift();
    this.cardView.pile += this.cardView.card ? 1 : 0;
    this.cardView.remaining = this.flashCards.length;
    this.cardView.showCard(card);
    this.ctx.sound.play("flip");
  }

  submit() {
    if (!this.running || this.okBtn.disabled) return;
    const q = this.questions[this.idx];
    let ok, given;
    if (q.extra.type === "chips") {
      const values = this.table.values();
      if (!values.length) return;
      const sum = values.reduce((a, b) => a + b, 0);
      ok = sum === q.answer;
      given = formatEuros(sum);
    } else {
      const text = this.answer.value.trim();
      if (!text) return;
      ok = q.check(text);
      given = text;
    }
    this.recordAnswer(ok, given);
  }

  skip() { if (this.running) this.recordAnswer(false, null); }

  recordAnswer(ok, given) {
    const q = this.questions[this.idx];
    clearInterval(this.flash);
    this.records.push({ category: q.category, correct: ok, duration: (performance.now() - this.qStart) / 1000 });
    this.given.push(given);
    this.ctx.sound.play("chip");
    this.idx++;
    if (this.idx >= this.questions.length) this.finish();
    else this.show();
  }

  finish() {
    if (!this.running) return;
    this.running = false;
    clearInterval(this.timer);
    clearInterval(this.flash);
    this.table.setInteractive(false);
    const totalTime = Math.min(this.duration, (performance.now() - this.t0) / 1000);
    const rep = ex.buildReport(this.records, this.questions.length, totalTime);
    this.onReport(rep);
    this.page(2);
    window.scrollTo(0, 0);
  }

  fillDetail(list) {
    clear(list, this.questions.map((q, i) => {
      let ok, given;
      if (i < this.records.length) { ok = this.records[i].correct; given = this.given[i] || "passée"; }
      else { ok = false; given = "temps écoulé"; }
      return h(`li.${ok ? "ok" : "ko"}`, `${i + 1}. [${ex.CATEGORY_NAMES[q.category]}] ${q.prompt}`, h("br"),
        h("span.dim", `Réponse : ${q.answerText()}` + (ok ? "" : `  —  vous : ${given}`)),
        ok ? null : [h("br"), h("span.dim", q.explanation)]);
    }));
  }

  onReport(rep) {
    const color = VERDICT_COLORS[rep.verdict];
    clear(this.ringBox, scoreRing(rep.score, 190, color));
    this.verdict.textContent = rep.verdict.toUpperCase();
    this.verdict.style.color = color;
    this.r.time.set(fmtTime(rep.total_time));
    this.r.ok.set(`${rep.correct} / ${this.questions.length}`);
    this.r.err.set(String(rep.errors + rep.unanswered));
    this.r.avg.set(`${rep.avg_time.toFixed(1).replace(".", ",")} s`);
    this.strengths.textContent = rep.strengths.map((s) => "✔  " + s).join("\n") || "—";
    this.weak.textContent = rep.weaknesses.map((s) => "▲  " + s).join("\n") || "Rien à signaler.";
    this.fillDetail(this.detail);
    const xp = this.ctx.record({ module: "exam", exercise: "examen", level: 1, duration: rep.total_time,
      correct: rep.correct, errors: rep.errors + rep.unanswered, success: rep.score >= 80, bestStreak: rep.correct,
      targetTime: ex.DURATION * 0.7, details: { score: rep.score, verdict: rep.verdict, categories: rep.by_category } });
    this.rXp.textContent = `+${xp} XP`;
  }

  onLeave() {
    document.removeEventListener("keydown", this.onKey);
    this.running = false;
    clearInterval(this.timer);
    clearInterval(this.flash);
    this.timeLbl.textContent = fmtTime(this.duration).slice(0, 5);
    if (this.pageIndex === 1) this.page(0);
  }
}
