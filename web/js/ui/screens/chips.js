// Distribution des jetons : composition au rack et décomposition de piles (port de ui/chip_screen.py).
import { h, clear, button, Segmented, Feedback, StatTile, Chronometer, screenHeader, fmtTime } from "../dom.js";
import { ChipTable, paintChipPiles } from "../chiptable.js";
import { Rng } from "../../core/rng.js";
import { formatEuros, parseEuros } from "../../core/num.js";
import * as ct from "../../logic/chip_training.js";

export class ChipScreen {
  constructor(ctx, app) {
    this.ctx = ctx;
    this.app = app;
    this.rng = new Rng();
    this.running = false;
    this.token = 0;
    this.chrono = new Chronometer();
    this.scoreLbl = h("div.num", { style: { padding: "4px 12px", border: "1px solid var(--border)", borderRadius: "9px", background: "#0B0F0D", fontSize: "20px" } }, "✔ 0  /  0");

    this.modeSeg = new Segmented([["compose", "Composition"], ["decompose", "Décomposition"]], "compose");
    this.levelSeg = new Segmented(Object.entries(ct.LEVELS).map(([k, v]) => [Number(k), v]), 1, null, true);
    this.startBtn = button("Commencer la série", "primary big-btn", () => this.start());
    const left = h("div.panel.col.side",
      h("div.dim", "MODE"), this.modeSeg.el,
      h("div.dim", { style: { marginTop: "8px" } }, "NIVEAU"), this.levelSeg.el,
      h("div.dim", { style: { fontSize: "13px", lineHeight: 1.45, whiteSpace: "pre-line" } },
        "Composition : cliquez un jeton du rack (ou glissez-le) pour le poser dans la zone de paiement. " +
        "Cliquez un jeton posé pour le reprendre.\n\n" +
        "Un montant exact avec trop de jetons est accepté, mais signalé : au casino, on paie avec le moins de jetons possible.\n\n" +
        "Aux niveaux 3 et 4, le compteur du montant posé est masqué."),
      h("div.spacer"), this.startBtn);

    this.progressLbl = h("span.dim");
    this.liveLbl = h("span.dim.num");
    this.prompt = h("div.question", { style: { fontSize: "29px" } }, "Choisissez un mode et un niveau, puis « Commencer la série ».");

    this.table = new ChipTable(ctx.sound, (t) => this.live(t));
    this.table.setInteractive(false);
    this.payBtn = button("Valider le paiement ⏎", "primary big-btn", () => this.validate());
    this.composePage = h("div.col", this.table.el,
      h("div.row.center", button("Effacer", "ghost", () => this.table.clear()), this.payBtn));

    this.pileCanvas = h("canvas", { style: { maxWidth: "100%", height: "auto" } });
    this.answer = h("input.answer", { type: "text", inputmode: "decimal", autocomplete: "off", placeholder: "Valeur en €",
      onkeydown: (e) => { if (e.key === "Enter") this.validate(); } });
    this.decomposePage = h("div.col.hidden", { style: { alignItems: "center" } }, this.pileCanvas,
      h("div.row.center.wrap", this.answer, button("Valider ⏎", "primary big-btn", () => this.validate())));

    this.resScore = h("div.big", { style: { fontSize: "58px", color: "var(--gold-light)", textAlign: "center" } });
    this.r = { time: new StatTile("Temps total"), chips: new StatTile("Paiements optimaux"), xp: new StatTile("XP gagnée") };
    this.resultPage = h("div.stage.hidden", this.resScore,
      h("div.tiles", { style: { width: "100%", maxWidth: "560px" } }, Object.values(this.r).map((t) => t.el)),
      button("Rejouer", "primary", () => this.start()));

    this.feedback = new Feedback();
    const center = h("div.panel.gold.col",
      h("div.row", this.progressLbl, h("div.spacer"), this.liveLbl),
      this.prompt, this.composePage, this.decomposePage, this.resultPage, this.feedback.el);

    this.history = h("ul.history", { style: { maxHeight: "620px" } });
    const right = h("div.panel.col.side", h("div.dim", "CORRECTIONS"), this.history);

    this.el = h("div.screen",
      screenHeader("Distribution des jetons", "Composez vite, avec les bons jetons : le moins possible",
        () => app.back(), this.scoreLbl, this.chrono.el),
      h("div.quiz", left, center, right));

    this.onKey = (e) => {
      if (e.key === "Enter" && this.running && this.mode === "compose" && e.target.tagName !== "BUTTON") {
        e.preventDefault();
        this.validate();
      }
    };
    paintChipPiles(this.pileCanvas, []);
  }

  onEnter() { document.addEventListener("keydown", this.onKey); }

  page(which) {
    this.composePage.classList.toggle("hidden", which !== 0);
    this.decomposePage.classList.toggle("hidden", which !== 1);
    this.resultPage.classList.toggle("hidden", which !== 2);
  }

  start() {
    this.token++;
    this.mode = this.modeSeg.value;
    this.level = this.levelSeg.value;
    const n = ct.SERIES_LENGTH;
    this.items = Array.from({ length: n }, () =>
      this.mode === "compose" ? ct.randomAmount(this.level, this.rng) : ct.randomStack(this.level, this.rng));
    this.idx = this.correct = this.errors = this.optimal = 0;
    clear(this.history);
    this.scoreLbl.textContent = "✔ 0  /  0";
    this.chrono.reset();
    this.chrono.start();
    this.running = true;
    this.modeSeg.setEnabled(false);
    this.levelSeg.setEnabled(false);
    this.startBtn.disabled = true;
    this.page(this.mode === "compose" ? 0 : 1);
    this.show();
  }

  show() {
    this.progressLbl.textContent = `Montant ${this.idx + 1} / ${this.items.length}`;
    this.feedback.clear();
    if (this.mode === "compose") {
      this.prompt.textContent = `Composez  ${formatEuros(this.items[this.idx])}`;
      this.table.clear();
      this.table.setInteractive(true);
      this.payBtn.disabled = false;
      this.live(0);
    } else {
      this.prompt.textContent = "Quelle est la valeur de cette pile ?";
      paintChipPiles(this.pileCanvas, this.items[this.idx]);
      this.answer.value = "";
      this.answer.disabled = false;
      this.answer.focus();
      this.liveLbl.textContent = "";
    }
  }

  live(total) {
    this.liveLbl.textContent = this.running && this.mode === "compose" && this.level <= 2 ? `Posé : ${formatEuros(total)}` : "";
  }

  validate() {
    if (!this.running) return;
    let ok, text;
    if (this.mode === "compose") {
      if (this.payBtn.disabled) return;
      const target = this.items[this.idx];
      const chk = ct.checkPayment(target, this.table.values());
      ok = chk.exact;
      this.feedback.show((ok ? "✔  " : "✘  ") + chk.message, ok && chk.adapted ? "ok" : ok ? "warn" : "ko");
      if (ok && chk.given_count <= chk.optimal_count) this.optimal++;
      text = `${formatEuros(target)} → ${ct.describe(this.table.values())}`;
      if (!ok) text += `  ·  conseillé : ${ct.describe(chk.optimal)}`;
      this.table.setInteractive(false);
      this.payBtn.disabled = true;
      if (!ok) {
        const tok = this.token;
        setTimeout(() => {
          if (tok !== this.token) return;
          this.table.setChips([...chk.optimal.entries()].flatMap(([v, k]) => Array(k).fill(v)));
          this.table.setInteractive(false);
        }, 1300);
      }
    } else {
      if (this.answer.disabled) return;
      const value = parseEuros(this.answer.value);
      if (value === null) return;
      const stack = this.items[this.idx];
      const target = ct.total(stack);
      ok = value === target;
      const msg = `${ct.describe(stack)} = ${formatEuros(target)}`;
      this.feedback.show((ok ? "✔  Exact ! " : "✘  Erreur : ") + msg, ok ? "ok" : "ko");
      text = msg + (ok ? "" : `  ·  vous : ${formatEuros(value)}`);
      this.answer.disabled = true;
    }
    if (ok) this.correct++; else this.errors++;
    this.ctx.sound.play(ok ? "ok" : "error");
    this.history.prepend(h(`li.${ok ? "ok" : "ko"}`, text));
    this.scoreLbl.textContent = `✔ ${this.correct}  /  ${this.correct + this.errors}`;
    const tok = this.token;
    setTimeout(() => { if (tok === this.token) this.next(); }, ok ? 1100 : 3200);
  }

  next() {
    if (!this.running) return;
    this.idx++;
    if (this.idx >= this.items.length) this.finish();
    else this.show();
  }

  finish() {
    this.running = false;
    const duration = this.chrono.stop();
    const n = this.items.length;
    const xp = this.ctx.record({ module: "chips", exercise: this.mode, level: this.level, duration,
      correct: this.correct, errors: this.errors, success: this.correct / n >= 0.8, bestStreak: this.correct,
      targetTime: 12 * n, details: { optimal: this.optimal } });
    this.resScore.textContent = `${this.correct} / ${n}`;
    this.r.time.set(fmtTime(duration));
    this.r.chips.set(this.mode === "compose" ? `${this.optimal} / ${n}` : "—");
    this.r.xp.set(`+${xp}`);
    this.prompt.textContent = "Série terminée";
    this.progressLbl.textContent = "";
    this.liveLbl.textContent = "";
    this.page(2);
    this.modeSeg.setEnabled(true);
    this.levelSeg.setEnabled(true);
    this.startBtn.disabled = false;
  }

  onLeave() {
    document.removeEventListener("keydown", this.onKey);
    this.token++;
    this.running = false;
    this.chrono.reset();
    this.table.clear();
    this.table.setInteractive(false);
    this.modeSeg.setEnabled(true);
    this.levelSeg.setEnabled(true);
    this.startBtn.disabled = false;
    this.page(0);
    this.prompt.textContent = "Choisissez un mode et un niveau, puis « Commencer la série ».";
    this.feedback.clear();
  }
}
