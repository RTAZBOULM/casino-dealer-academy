// Séries de questions : calcul mental et tables / roulette (port de ui/training_screen.py).
import { h, clear, button, Segmented, Feedback, StatTile, Bar, Chronometer, screenHeader, fmtTime, dataTable } from "../dom.js";
import { Rng } from "../../core/rng.js";
import * as mentalMath from "../../logic/mental_math.js";
import * as multiplication from "../../logic/multiplication.js";

export class QuizScreen {
  // Les sous-classes définissent : get title(), get subtitle(), get moduleKey().
  constructor(ctx, app) {
    this.ctx = ctx;
    this.app = app;
    this.rng = new Rng();
    this.running = false;
    this.token = 0;
    this.levels = this.levelOptions();

    this.chrono = new Chronometer();
    this.scoreLbl = h("div.num", { style: { padding: "4px 12px", border: "1px solid var(--border)", borderRadius: "9px", background: "#0B0F0D", fontSize: "20px" } }, "✔ 0  /  0");

    this.levelSeg = new Segmented(Object.entries(this.levels).map(([k, v]) => [Number(k), v]), 1, null, true);
    this.startBtn = button("Commencer la série", "primary big-btn", () => this.start());
    const left = h("div.panel.col.side", h("div.dim", "NIVEAU"), this.levelSeg.el, this.buildOptions(), h("div.spacer"), this.startBtn);

    // Page d'accueil
    this.introPage = h("div.stage",
      h("div.section", { style: { fontSize: "27px" } }, this.title),
      h("div.dim", { style: { maxWidth: "560px", textAlign: "center", whiteSpace: "pre-line", lineHeight: 1.5 } }, this.intro()),
      button("Commencer  ▸", "primary big-btn", () => this.start()));

    // Page question
    this.progressLbl = h("span.dim");
    this.limitLbl = h("span.dim");
    this.seriesBar = new Bar("thin");
    this.countdown = new Bar("thin countdown");
    this.questionLbl = h("div.question");
    this.answer = h("input.answer", { type: "text", inputmode: "decimal", autocomplete: "off", placeholder: "Votre réponse",
      onkeydown: (e) => { if (e.key === "Enter") this.validate(); } });
    this.okBtn = button("Valider ⏎", "primary big-btn", () => this.validate());
    this.feedback = new Feedback();
    this.questionPage = h("div.col.hidden", { style: { gap: "14px", minHeight: "430px" } },
      h("div.row", this.progressLbl, h("div.spacer"), this.limitLbl),
      this.seriesBar.el, this.countdown.el,
      h("div.stage", { style: { minHeight: "220px" } }, this.questionLbl,
        h("div.row.center.wrap", this.answer, this.okBtn)),
      this.feedback.el);

    // Page bilan
    this.resTitle = h("div.section", { style: { fontSize: "29px", textAlign: "center" } }, "Série terminée");
    this.resScore = h("div.big", { style: { fontSize: "60px", color: "var(--gold-light)", textAlign: "center" } });
    this.r = { time: new StatTile("Temps total"), avg: new StatTile("Temps moyen"), streak: new StatTile("Meilleure série"), xp: new StatTile("XP gagnée") };
    this.resMsg = h("div.dim", { style: { textAlign: "center" } });
    this.nextLvl = button("Niveau suivant ▸", "", () => this.nextLevel());
    this.resultPage = h("div.stage.hidden", this.resTitle, this.resScore,
      h("div.tiles", { style: { width: "100%", maxWidth: "620px" } }, Object.values(this.r).map((t) => t.el)),
      this.resMsg, h("div.row", button("Rejouer", "primary", () => this.start()), this.nextLvl));

    const center = h("div.panel.gold.col", this.introPage, this.questionPage, this.resultPage);
    const right = h("div.panel.col.side", this.buildRight());

    this.el = h("div.screen",
      screenHeader(this.title, this.subtitle, () => app.back(), this.scoreLbl, this.chrono.el),
      h("div.quiz", left, center, right));
  }

  // ------------------------------------------------ à personnaliser
  levelOptions() { return {}; }
  intro() { return ""; }
  buildOptions() { return null; }
  buildRight() {
    this.history = h("ul.history", { style: { flex: 1, maxHeight: "520px" } });
    return [h("div.dim", "RÉPONSES DE LA SÉRIE"), this.history];
  }
  makeSeries() { throw new Error("à définir"); }
  exerciseName(level) { return `niveau ${level}`; }
  targetTime(n) { return 6 * n; }

  page(which) {
    this.introPage.classList.toggle("hidden", which !== 0);
    this.questionPage.classList.toggle("hidden", which !== 1);
    this.resultPage.classList.toggle("hidden", which !== 2);
  }

  // ------------------------------------------------------ déroulé
  start() {
    this.token++;
    this.level = this.levelSeg.value;
    this.questions = this.makeSeries(this.level);
    this.idx = this.correct = this.errors = this.streak = this.bestStreak = 0;
    clear(this.history);
    this.chrono.reset();
    this.chrono.start();
    this.running = true;
    this.levelSeg.setEnabled(false);
    this.startBtn.disabled = true;
    this.page(1);
    this.feedback.clear();
    this.scoreLbl.textContent = "✔ 0  /  0";
    this.showQuestion();
  }

  showQuestion() {
    const q = this.questions[this.idx];
    this.progressLbl.textContent = `Question ${this.idx + 1} / ${this.questions.length}`;
    this.seriesBar.set(this.idx / this.questions.length);
    this.questionLbl.textContent = q.prompt;
    this.questionLbl.classList.toggle("long", q.prompt.length >= 30);
    this.answer.value = "";
    this.answer.disabled = false;
    this.okBtn.disabled = false;
    this.answer.focus();
    this.qStart = performance.now();
    this.countdown.el.classList.toggle("hidden", !q.time_limit);
    this.limitLbl.textContent = q.time_limit ? `Temps limite : ${Math.round(q.time_limit)} s` : "";
    clearInterval(this.qTimer);
    if (q.time_limit) {
      this.countdown.set(1);
      this.qTimer = setInterval(() => this.tickLimit(), 50);
    }
  }

  tickLimit() {
    const q = this.questions[this.idx];
    const left = q.time_limit - (performance.now() - this.qStart) / 1000;
    this.countdown.set(left / q.time_limit);
    if (left <= 0) {
      clearInterval(this.qTimer);
      this.judge(null, true);
    }
  }

  validate() {
    if (!this.running || this.answer.disabled) return;
    const text = this.answer.value.trim();
    if (!text) return;
    this.judge(text);
  }

  judge(text, timeout = false) {
    clearInterval(this.qTimer);
    const q = this.questions[this.idx];
    const ok = text !== null && q.check(text);
    this.answer.disabled = true;
    this.okBtn.disabled = true;
    let given = "";
    if (ok) {
      this.correct++;
      this.streak++;
      this.bestStreak = Math.max(this.bestStreak, this.streak);
      this.feedback.show(`✔  Exact !  ${q.explanation}`, "ok");
      this.ctx.sound.play("ok");
    } else {
      this.errors++;
      this.streak = 0;
      given = timeout ? "temps écoulé" : text || "—";
      this.feedback.show(`✘  ${timeout ? "Temps écoulé" : "Erreur"} — réponse attendue : ${q.answerText()}.  ${q.explanation}`, "ko");
      this.ctx.sound.play("error");
    }
    const short = q.prompt.length > 60 ? q.prompt.slice(0, 60) + "…" : q.prompt;
    this.history.prepend(h(`li.${ok ? "ok" : "ko"}`, short, h("br"),
      h("span.dim", `→ ${q.answerText()}${ok ? "" : `  (vous : ${given})`}`)));
    this.scoreLbl.textContent = `✔ ${this.correct}  /  ${this.correct + this.errors}`;
    const tok = this.token;
    setTimeout(() => { if (tok === this.token) this.next(); }, ok ? 700 : 2400);
  }

  next() {
    if (!this.running) return;
    this.idx++;
    if (this.idx >= this.questions.length) this.finish();
    else this.showQuestion();
  }

  finish() {
    this.running = false;
    const duration = this.chrono.stop();
    const n = this.questions.length;
    const success = this.correct / n >= 0.8;
    const xp = this.ctx.record({ module: this.moduleKey, exercise: this.exerciseName(this.level), level: this.level,
      duration, correct: this.correct, errors: this.errors, success, bestStreak: this.bestStreak, targetTime: this.targetTime(n) });
    this.seriesBar.set(1);
    this.resScore.textContent = `${this.correct} / ${n}`;
    this.r.time.set(fmtTime(duration));
    this.r.avg.set(`${(duration / n).toFixed(1).replace(".", ",")} s`);
    this.r.streak.set(String(this.bestStreak));
    this.r.xp.set(`+${xp}`);
    this.resMsg.textContent = this.correct === n
      ? "Sans faute ! Passez au niveau suivant ou battez votre temps."
      : success ? "Série réussie (80 % ou plus). Revoyez les erreurs dans la liste à droite."
        : "Série à retravailler : visez au moins 8 bonnes réponses sur 10.";
    this.resTitle.textContent = success ? "Série réussie" : "Série terminée";
    const maxLevel = Math.max(...Object.keys(this.levels).map(Number));
    this.nextLvl.classList.toggle("hidden", this.level >= maxLevel);
    this.page(2);
    this.levelSeg.setEnabled(true);
    this.startBtn.disabled = false;
  }

  nextLevel() {
    const maxLevel = Math.max(...Object.keys(this.levels).map(Number));
    this.levelSeg.set(Math.min(maxLevel, this.level + 1));
    this.start();
  }

  onLeave() {
    this.token++;
    this.running = false;
    clearInterval(this.qTimer);
    this.chrono.reset();
    this.levelSeg.setEnabled(true);
    this.startBtn.disabled = false;
    this.page(0);
  }
}

export class MentalMathScreen extends QuizScreen {
  get moduleKey() { return "mental"; }
  levelOptions() { return mentalMath.LEVELS; }
  get title() { return "Calcul mental"; }
  get subtitle() { return "Rapidité et exactitude : la base du métier"; }
  intro() {
    return "Séries de 10 calculs chronométrés : additions de mises, rendus de monnaie,\n" +
      "demi-euros et paiements du blackjack. Saisissez la réponse puis Entrée.\n" +
      "Les montants s'écrivent avec une virgule : 22,50.";
  }
  makeSeries(level) { return mentalMath.series(level, this.rng); }
  targetTime(n) { return ({ 1: 5, 2: 7, 3: 9, 4: 12 }[this.level] ?? 8) * n; }
}

const TABLE_LEVELS = Object.fromEntries(Object.entries(multiplication.LEVELS).map(([k, v]) => [k, v[0]]));

export class MultiplicationScreen extends QuizScreen {
  get moduleKey() { return "multiplication"; }
  get title() { return "Tables de multiplication"; }
  get subtitle() { return "x5, x8, x11, x17, x35 — les paiements de la roulette"; }
  levelOptions() { return TABLE_LEVELS; }
  intro() {
    return "Mode tables : « 17 × 8 = ? », le plus vite possible.\n" +
      "Mode roulette : calculez le gain d'un joueur (plein 35:1, cheval 17:1,\n" +
      "transversale 11:1, carré 8:1, sixain 5:1). Le tableau de référence est à droite.";
  }
  buildOptions() {
    this.modeSeg = new Segmented([["tables", "Tables"], ["roulette", "Roulette"]], "tables", (m) => this.modeChanged(m));
    return h("div.col", { style: { marginTop: "10px" } }, h("div.dim", "MODE"), this.modeSeg.el);
  }
  modeChanged(mode) {
    const opts = mode === "roulette" ? multiplication.ROULETTE_LEVELS : TABLE_LEVELS;
    for (const [k, b] of this.levelSeg.buttons) {
      b.classList.toggle("hidden", !(k in opts));
      if (k in opts) b.textContent = opts[k];
    }
    if (!(this.levelSeg.value in opts)) this.levelSeg.set(1);
    this.levels = opts;
  }
  buildRight() {
    this.history = h("ul.history", { style: { maxHeight: "520px" } });
    const t = multiplication.table();
    const ref = dataTable([["", ""], ...multiplication.MULTIPLIERS.map((m) => [`x ${m}`, "n"])],
      multiplication.FACTORS.map((f, i) => [h("b.gold-text", `x ${f}`), ...multiplication.MULTIPLIERS.map((m) => t[m][i])]));
    ref.classList.add("ref-table");
    const refPane = h("div.scroll.hidden", { style: { maxHeight: "520px" } }, ref);
    const histPane = h("div", this.history);
    const tabs = h("div.tabs");
    const mk = (label, pane, on) => {
      const b = h(`button${on ? ".on" : ""}`, { type: "button", onclick: () => {
        for (const x of tabs.children) x.classList.remove("on");
        b.classList.add("on");
        histPane.classList.toggle("hidden", pane !== histPane);
        refPane.classList.toggle("hidden", pane !== refPane);
      } }, label);
      return b;
    };
    tabs.append(mk("Réponses", histPane, true), mk("Tableau de référence", refPane, false));
    return [tabs, h("div.tab-pane", histPane, refPane)];
  }
  makeSeries(level) {
    const roulette = this.modeSeg.value === "roulette";
    return multiplication.series(level, roulette, this.rng, roulette ? 10 : multiplication.SERIES_LENGTH);
  }
  exerciseName(level) { return `${this.modeSeg.value} ${level}`; }
  targetTime(n) { return (this.modeSeg.value === "roulette" ? 10 : 4) * n; }
}
