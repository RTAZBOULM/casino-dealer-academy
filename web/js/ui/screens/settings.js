// Réglages : règles du blackjack, préférences, sauvegarde et remise à zéro (port de ui/settings_screen.py).
import { h, button, Feedback, screenHeader, confirmBox } from "../dom.js";
import { DEFAULT_RULES, DEFAULT_SETTINGS } from "../../logic/config.js";
import { isoDate } from "../../logic/progression.js";

function select(options) {
  return h("select", options.map(([v, t]) => h("option", { value: JSON.stringify(v) }, t)));
}
const setSel = (sel, v) => { sel.value = JSON.stringify(v); };
const getSel = (sel) => JSON.parse(sel.value);

function check(label) {
  const input = h("input", { type: "checkbox" });
  return [input, h("label.check", input, label)];
}

const formRow = (label, field) => h("div.row.wrap", { style: { gap: "14px" } },
  h("div.dim", { style: { width: "190px", textAlign: "right" } }, label), field);

export class SettingsScreen {
  constructor(ctx, app) {
    this.ctx = ctx;
    this.payout = select([["3:2", "3 contre 2 (classique)"], ["6:5", "6 contre 5"], ["1:1", "1 contre 1"]]);
    this.style = select([[true, "Européennes (pas de carte cachée)"], [false, "Américaines (carte cachée, vérification du BJ)"]]);
    let soft17Row, doubleRow, splitRow, soundRow;
    [this.soft17, soft17Row] = check("Le croupier tire sur 17 souple (As + 6)");
    this.push = select([["rendue", "Égalité : la mise est rendue"], ["perdue", "Égalité : le croupier gagne"]]);
    this.decks = select([1, 2, 3, 4, 5, 6, 7, 8].map((n) => [n, `${n} jeu${n > 1 ? "x" : ""}`]));
    [this.double, doubleRow] = check("Les joueurs peuvent doubler (Intermédiaire et Expert)");
    [this.split, splitRow] = check("Les joueurs peuvent séparer les paires (Expert)");
    this.players = select([1, 2, 3, 4, 5].map((n) => [n, `${n} joueur${n > 1 ? "s" : ""}`]));
    [this.sound, soundRow] = check("Sons de cartes et de jetons");
    this.speed = select([[0.6, "Rapide"], [1.0, "Normale"], [1.5, "Lente"]]);
    this.feedback = new Feedback();
    this.fileInput = h("input.hidden", { type: "file", accept: ".json,application/json", onchange: (e) => this.importFile(e) });

    const rules = h("div.panel.gold.col", { style: { flex: 3, minWidth: "320px", gap: "14px" } },
      h("div.section", "RÈGLES DU BLACKJACK"),
      formRow("Paiement du blackjack", this.payout), formRow("Règles", this.style), formRow("Croupier", soft17Row),
      formRow("Égalités", this.push), formRow("Sabot", this.decks), formRow("Doubler", doubleRow),
      formRow("Séparer", splitRow), formRow("Joueurs (Intermédiaire)", this.players));
    const prefs = h("div.panel.col", { style: { flex: 2, minWidth: "300px", gap: "12px" } },
      h("div.section", "PRÉFÉRENCES"), formRow("Son", soundRow), formRow("Animations", this.speed),
      button("Enregistrer les réglages", "primary big-btn", () => this.save()),
      button("Revenir aux réglages par défaut", "", () => this.defaults()),
      this.feedback.el,
      h("div.section", { style: { marginTop: "10px" } }, "MA PROGRESSION"),
      h("div.dim", { style: { fontSize: "13px" } },
        "Votre progression est enregistrée dans ce navigateur, sur cet appareil. Exportez-la pour la garder ou la reprendre ailleurs."),
      h("div.row.wrap", button("Exporter ma progression", "", () => this.exportFile()),
        button("Importer une sauvegarde", "", () => this.fileInput.click()), this.fileInput),
      h("div.spacer"),
      h("div.dim", "ZONE SENSIBLE"),
      button("Remettre le profil à zéro", "danger", () => this.resetProfile()));
    this.el = h("div.screen",
      screenHeader("Réglages", "Règles de la table et préférences", () => app.back()),
      h("div.row", { style: { alignItems: "stretch", flexWrap: "wrap", gap: "16px" } }, rules, prefs));
    this.load();
  }

  onEnter() {
    this.load();
    this.feedback.clear();
  }

  load(rules = null, settings = null) {
    const r = rules || this.ctx.db.rules();
    const s = settings || this.ctx.settings;
    setSel(this.payout, r.blackjack_payout);
    setSel(this.style, r.european);
    this.soft17.checked = !!r.dealer_hits_soft17;
    setSel(this.push, r.push_rule);
    setSel(this.decks, Number(r.decks));
    this.double.checked = !!r.allow_double;
    this.split.checked = !!r.allow_split;
    setSel(this.players, Number(s.bj_players ?? 4));
    this.sound.checked = s.sound !== false;
    setSel(this.speed, Number(s.animation_speed ?? 1));
    if (!this.speed.value || this.speed.selectedIndex < 0) setSel(this.speed, 1.0);
  }

  save() {
    const rules = {
      decks: getSel(this.decks), blackjack_payout: getSel(this.payout), dealer_hits_soft17: this.soft17.checked,
      european: getSel(this.style), push_rule: getSel(this.push), allow_double: this.double.checked, allow_split: this.split.checked,
    };
    const settings = { ...this.ctx.settings, sound: this.sound.checked, animation_speed: getSel(this.speed), bj_players: getSel(this.players) };
    this.ctx.save(settings, rules);
    this.feedback.show("✔  Réglages enregistrés. Ils s'appliquent au prochain coup.", "ok");
  }

  defaults() {
    this.load({ ...DEFAULT_RULES }, { ...DEFAULT_SETTINGS });
    this.feedback.show("Réglages par défaut chargés : cliquez sur « Enregistrer ».", "warn");
  }

  exportFile() {
    const blob = new Blob([this.ctx.db.exportJson()], { type: "application/json" });
    const a = h("a", { href: URL.createObjectURL(blob), download: `casino-dealer-academy-${isoDate()}.json` });
    document.body.append(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(a.href), 2000);
    this.feedback.show("✔  Sauvegarde exportée (fichier .json).", "ok");
  }

  async importFile(e) {
    const file = e.target.files[0];
    e.target.value = "";
    if (!file) return;
    const ok = await confirmBox("Importer une sauvegarde",
      "La progression actuelle de ce navigateur sera remplacée par celle du fichier. Continuer ?", "Importer", "Annuler", true);
    if (!ok) return;
    try {
      this.ctx.db.importJson(await file.text());
      this.ctx.settings = this.ctx.db.settings();
      this.ctx.sound.enabled = this.ctx.settings.sound !== false;
      this.ctx.emit("xp_changed");
      this.ctx.emit("rules_changed");
      this.load();
      this.feedback.show("✔  Sauvegarde importée.", "ok");
    } catch (err) {
      this.feedback.show(`✘  Import impossible : ${err.message}`, "ko");
    }
  }

  async resetProfile() {
    const ok = await confirmBox("Remettre le profil à zéro",
      "Tous vos essais, votre expérience, votre grade et votre rang classé seront effacés. Cette action est définitive. Continuer ?",
      "Oui, tout effacer", "Annuler", true);
    if (!ok) return;
    this.ctx.db.reset();
    this.ctx.emit("xp_changed");
    this.feedback.show("Profil remis à zéro.", "warn");
  }
}
