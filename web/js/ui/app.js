// Point d'entrée : navigation entre écrans par l'adresse (#/menu, #/blackjack...).
import { AppContext } from "./context.js";
import { PromotionOverlay } from "./overlay.js";
import { h, toast } from "./dom.js";

const FACTORIES = {
  menu: () => import("./screens/menu.js").then((m) => m.MainMenu),
  mental: () => import("./screens/training.js").then((m) => m.MentalMathScreen),
  multiplication: () => import("./screens/training.js").then((m) => m.MultiplicationScreen),
  cards: () => import("./screens/cards.js").then((m) => m.CardTrainingScreen),
  chips: () => import("./screens/chips.js").then((m) => m.ChipScreen),
  blackjack: () => import("./screens/blackjack.js").then((m) => m.BlackjackScreen),
  exam: () => import("./screens/exam.js").then((m) => m.ExamScreen),
  ranked: () => import("./screens/ranked.js").then((m) => m.RankedScreen),
  stats: () => import("./screens/stats.js").then((m) => m.StatisticsScreen),
  settings: () => import("./screens/settings.js").then((m) => m.SettingsScreen),
};

export class App {
  constructor(root) {
    this.root = root;
    this.ctx = new AppContext();
    this.overlay = new PromotionOverlay(this.ctx);
    this.screens = {};
    this.current = null;
    this.currentKey = null;
    window.addEventListener("hashchange", () => this.route());
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && this.current && this.currentKey !== "menu" && !document.querySelector(".modal-back")) {
        e.preventDefault();
        this.back();
      }
    });
    if (!this.ctx.db.persistent) {
      setTimeout(() => toast("Sauvegarde impossible dans ce navigateur (navigation privée ?) : la progression sera perdue à la fermeture.", 6000), 800);
    }
    this.route();
  }

  go(key) {
    const target = `#/${key}`;
    if (location.hash !== target) location.hash = target;
    else this.route();
  }

  /** Retour au menu ; l'écran peut refuser (partie en cours à confirmer). */
  async back() {
    if (this.current && this.current.canLeave) {
      const ok = await this.current.canLeave();
      if (!ok) return;
    }
    this.go("menu");
  }

  async route() {
    let key = (location.hash.match(/^#\/(\w+)/) || [])[1] || "menu";
    if (!FACTORIES[key]) key = "menu";
    if (key === this.currentKey) return;
    if (!this.screens[key]) {
      const Cls = await FACTORIES[key]();
      this.screens[key] = new Cls(this.ctx, this);
    }
    const next = this.screens[key];
    if (this.current && this.current !== next && this.current.onLeave) this.current.onLeave();
    this.current = next;
    this.currentKey = key;
    this.root.replaceChildren(next.el);
    next.el.classList.remove("screen-anim");
    void next.el.offsetWidth;
    next.el.classList.add("screen-anim");
    window.scrollTo(0, 0);
    if (next.onEnter) next.onEnter();
  }
}

const root = document.getElementById("app");
window.app = new App(root);
document.body.append(h("footer.site", "Casino Dealer Academy · entraînement au métier de croupier · progression enregistrée dans ce navigateur"));
