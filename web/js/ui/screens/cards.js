// Exercices avec les cartes, fiche CCA (port de CardTrainingScreen).
import { h, clear, button, Segmented, Feedback, Chronometer, screenHeader, fmtTime, dataTable } from "../dom.js";
import { CardView } from "../cardview.js";
import { Rng } from "../../core/rng.js";
import { parseEuros } from "../../core/num.js";
import { CardExercise, EXERCISES } from "../../logic/card_training.js";

const TARGETS = { ex1: 120, ex2: 120, ex3: 240 };

export class CardTrainingScreen {
  constructor(ctx, app) {
    this.ctx = ctx;
    this.app = app;
    this.rng = new Rng();
    this.ex = null;
    this.chrono = new Chronometer();

    this.exSeg = new Segmented(Object.entries(EXERCISES), "ex1", () => this.loadTable(), true);
    this.modeSeg = new Segmented([["chaque", "À chaque carte"], ["surprise", "Surprise"]], "chaque");
    this.startBtn = button("Commencer l'essai", "primary big-btn", () => this.start());
    const left = h("div.panel.col.side",
      h("div.dim", "EXERCICE"), this.exSeg.el,
      h("div.dim", { style: { marginTop: "8px" } }, "CONTRÔLE"), this.modeSeg.el,
      h("div.dim", { style: { fontSize: "13px", lineHeight: 1.45, whiteSpace: "pre-line" } },
        "Partez de 0 et additionnez les cartes une par une jusqu'à 180 (exercice 1), " +
        "ou partez de 180 et déduisez-les jusqu'à 0 (exercice 2). L'exercice 3 enchaîne les deux.\n\n" +
        "Une erreur en chemin : recommencez !\n\n" +
        "Mode surprise : passez les cartes avec Espace ; le total vous est demandé à des moments imprévus.\n\n" +
        "Démarrez lentement : la vitesse s'acquiert au fur et à mesure."),
      h("div.spacer"), this.startBtn);

    this.status = h("div.instruction", { style: { textAlign: "left" } }, "Choisissez un exercice puis « Commencer l'essai ».");
    this.totalHint = h("span.dim");
    this.cardView = new CardView();
    this.answer = h("input.answer", { type: "text", inputmode: "numeric", autocomplete: "off", placeholder: "Total", disabled: true,
      onkeydown: (e) => { if (e.key === "Enter") this.validate(); } });
    this.okBtn = button("Valider ⏎", "primary big-btn", () => this.validate(), { disabled: true });
    this.nextBtn = button("Carte suivante  ␣", "orange big-btn hidden", () => this.nextCard());
    this.feedback = new Feedback();
    const center = h("div.panel.gold.col",
      h("div.row", this.status, h("div.spacer"), this.totalHint),
      this.cardView.el,
      h("div.row.center.wrap", this.answer, this.okBtn, this.nextBtn),
      this.feedback.el);

    this.tableTitle = h("div.dim");
    this.tableBox = h("div.scroll", { style: { maxHeight: "560px" } });
    this.bestLbl = h("div.dim");
    const right = h("div.panel.col.side", h("div.section", "TABLEAU DES ESSAIS"), this.tableTitle, this.tableBox, this.bestLbl);

    this.el = h("div.screen",
      screenHeader("Exercices avec les cartes", "Jeu de 52 cartes sans les 10 ni les figures : 36 cartes, total 180",
        () => app.back(), this.chrono.el),
      h("div.quiz", left, center, right));

    this.onKey = (e) => {
      if (e.code === "Space" && e.target !== this.answer && !(e.target instanceof HTMLButtonElement)) {
        e.preventDefault();
        this.nextCard();
      } else if (e.code === "Space" && e.target === this.nextBtn) {
        e.preventDefault();
        this.nextCard();
      }
    };
    this.loadTable();
  }

  onEnter() {
    document.addEventListener("keydown", this.onKey);
    this.loadTable();
  }

  loadTable() {
    const ex = this.exSeg.value;
    const rows = this.ctx.db.attempts({ module: "cards", exercise: ex, newestFirst: false }).slice(-25);
    const cells = [];
    for (let i = 0; i < 25; i++) {
      const a = rows[i];
      cells.push([String(i + 1).padStart(2, "0"), a ? fmtTime(a.duration) : "",
        a ? h(`b.${a.success ? "ok" : "ko"}`, a.success ? "OK" : "KO") : ""]);
    }
    clear(this.tableBox, dataTable([["Essai", ""], ["Temps", "n"], ["OK/KO", ""]], cells));
    this.tableTitle.textContent = EXERCISES[ex];
    const all = this.ctx.db.attempts({ module: "cards", exercise: ex });
    const ok = all.filter((r) => r.success).map((r) => r.duration);
    this.bestLbl.textContent = !all.length ? "Aucun essai."
      : `Meilleur temps : ${ok.length ? fmtTime(Math.min(...ok)) : "—"}  ·  ${ok.length} réussi(s) sur ${all.length}`;
  }

  start() {
    const ex = this.exSeg.value, mode = this.modeSeg.value;
    this.ex = new CardExercise({ exercise: ex, mode, rng: this.rng });
    this.correctInputs = 0;
    this.chrono.reset();
    this.chrono.start();
    this.startBtn.textContent = "Recommencer";
    this.feedback.clear();
    this.status.textContent = `Départ : ${this.ex.startTotal}.  ` + (ex !== "ex2" ? "Additionnez !" : "Soustrayez !");
    this.showCurrent();
  }

  showCurrent() {
    const step = this.ex.current;
    this.cardView.pile = this.ex.index;
    this.cardView.remaining = this.ex.cardsTotal - this.ex.index - 1;
    this.cardView.showCard(step.card);
    this.ctx.sound.play("flip");
    const surprise = this.ex.mode === "surprise";
    this.totalHint.textContent = `Carte ${this.ex.index + 1} / ${this.ex.cardsTotal}`;
    if (surprise && !step.checkpoint) {
      this.answer.disabled = true;
      this.okBtn.disabled = true;
      this.nextBtn.classList.remove("hidden");
      this.nextBtn.disabled = false;
      this.nextBtn.focus();
    } else {
      this.nextBtn.classList.toggle("hidden", !surprise);
      this.nextBtn.disabled = true;
      this.answer.disabled = false;
      this.okBtn.disabled = false;
      this.answer.value = "";
      this.answer.focus();
      if (surprise) this.feedback.show("CONTRÔLE ! Annoncez le total après cette carte.", "warn");
    }
  }

  nextCard() {
    if (!this.ex || this.ex.finished || this.nextBtn.classList.contains("hidden") || this.nextBtn.disabled) return;
    this.ex.advance();
    this.showCurrent();
  }

  validate() {
    if (!this.ex || this.ex.finished || this.answer.disabled) return;
    const text = this.answer.value.trim();
    if (!text) return;
    const value = parseEuros(text);
    const res = this.ex.submit(value === null || value % 100 ? null : value / 100);
    if (res.correct) {
      this.correctInputs++;
      if (this.ex.finished) { this.finish(); return; }
      if (this.ex.exercise === "ex3" && this.ex.index === 36) {
        this.feedback.show("180 atteint ! Enchaînez : soustrayez jusqu'à 0.", "ok");
        this.ctx.sound.play("ok");
        this.status.textContent = "Deuxième phase : de 180 à 0.";
      } else if (this.ex.mode === "surprise") {
        this.feedback.show("✔  Exact, continuez.", "ok");
      }
      this.showCurrent();
    } else {
      this.ctx.sound.play("error");
      this.finish(res.explanation);
    }
  }

  finish(error = null) {
    const duration = this.chrono.stop();
    const ok = error === null;
    this.answer.disabled = true;
    this.okBtn.disabled = true;
    this.nextBtn.classList.add("hidden");
    const target = TARGETS[this.ex.exercise] * (this.ex.mode === "surprise" ? 0.8 : 1);
    const xp = this.ctx.record({ module: "cards", exercise: this.ex.exercise, level: this.ex.mode === "chaque" ? 1 : 2,
      duration, correct: this.correctInputs, errors: ok ? 0 : 1, success: ok, bestStreak: this.correctInputs,
      targetTime: target, details: { mode: this.ex.mode, cards: this.ex.index } });
    if (ok) {
      this.ctx.sound.play("levelup");
      this.status.textContent = `OK — ${this.ex.steps.at(-1).after} atteint en ${fmtTime(duration)}`;
      this.feedback.show(`✔  Bravo ! Exercice réussi en ${fmtTime(duration)}. +${xp} XP`, "ok");
    } else {
      this.status.textContent = `KO — carte ${this.ex.index + 1} / ${this.ex.cardsTotal}`;
      this.feedback.show(`✘  ${error}  (+${xp} XP)`, "ko");
    }
    this.loadTable();
  }

  onLeave() {
    document.removeEventListener("keydown", this.onKey);
    this.ex = null;
    this.chrono.reset();
    this.answer.disabled = true;
    this.okBtn.disabled = true;
    this.nextBtn.classList.add("hidden");
    this.cardView.pile = this.cardView.remaining = 0;
    this.cardView.showCard(null, false);
    this.startBtn.textContent = "Commencer l'essai";
    this.status.textContent = "Choisissez un exercice puis « Commencer l'essai ».";
    this.totalHint.textContent = "";
    this.feedback.clear();
  }
}
