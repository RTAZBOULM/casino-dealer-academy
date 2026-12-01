// Configuration générale (port de config.py). Montants en CENTIMES.
export { formatEuros, parseEuros } from "../core/num.js";

export const APP_NAME = "CASINO DEALER ACADEMY";
export const APP_SLOGAN = "La précision du calcul, la maîtrise du jeu.";
export const APP_VERSION = "1.0 web";

export const COLORS = {
  bg: "#0E1311",
  bg_panel: "#151C19",
  bg_panel_2: "#1B2420",
  border: "#2A3530",
  gold: "#D4AF37",
  gold_light: "#F1D37A",
  gold_dark: "#9C7C1E",
  orange: "#F28C28",
  text: "#ECE6D6",
  text_dim: "#9AA39E",
  ok: "#3FBF7F",
  ko: "#E0524A",
  felt: "#0F5A36",
  felt_dark: "#083A22",
  felt_line: "#E8D28A",
};

const chip = (value, label, color, accent, text) => ({ value, label, color, accent, text });

export const CHIPS = [
  chip(50, "0,50", "#B9BEC4", "#5B6470", "#1D2329"),
  chip(100, "1", "#F4F1E8", "#2B6CB0", "#1B2A3A"),
  chip(200, "2", "#E8C547", "#7A5A0E", "#2A2108"),
  chip(500, "5", "#C62828", "#F5F5F5", "#FFFFFF"),
  chip(1000, "10", "#1E5BB8", "#F5F5F5", "#FFFFFF"),
  chip(2000, "20", "#E67E22", "#FFF3E0", "#FFFFFF"),
  chip(2500, "25", "#2E8B57", "#F5F5F5", "#FFFFFF"),
  chip(5000, "50", "#E58FB5", "#5A1F3B", "#3A0F24"),
  chip(10000, "100", "#1A1A1A", "#D4AF37", "#F1D37A"),
  chip(50000, "500", "#6A1B9A", "#F1D37A", "#FFFFFF"),
];
export const CHIP_VALUES = CHIPS.map((c) => c.value);
export const CHIP_BY_VALUE = Object.fromEntries(CHIPS.map((c) => [c.value, c]));

export const GRADES = [
  [0, "Débutant"],
  [500, "Apprenti croupier"],
  [1500, "Croupier junior"],
  [3500, "Croupier confirmé"],
  [7000, "Croupier expert"],
];

export const MODULES = {
  mental: "Calcul mental",
  blackjack: "Simulateur blackjack",
  chips: "Distribution des jetons",
  multiplication: "Tables de multiplication",
  cards: "Exercices avec les cartes",
  exam: "Mode examen",
  ranked: "Partie classée",
};

export const DEFAULT_RULES = {
  decks: 6,
  blackjack_payout: "3:2",
  dealer_hits_soft17: false,
  european: true,
  push_rule: "rendue",
  allow_double: true,
  allow_split: true,
};

export const DEFAULT_SETTINGS = {
  sound: true,
  animation_speed: 1.0,
  bj_players: 4,
};

export const PAYOUT_LABELS = { "3:2": "3 CONTRE 2", "6:5": "6 CONTRE 5", "1:1": "1 CONTRE 1" };
