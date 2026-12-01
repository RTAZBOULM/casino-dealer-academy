// Outils numériques et formats français. Les montants sont en CENTIMES entiers.

/** round() de Python : arrondi au pair le plus proche sur les .5 exacts. */
export function pyRound(x) {
  const f = Math.floor(x);
  const d = x - f;
  if (d > 0.5) return f + 1;
  if (d < 0.5) return f;
  return f % 2 === 0 ? f : f + 1;
}

/** Division entière façon Python (//), arrondie vers le bas. */
export function floorDiv(a, b) {
  return Math.floor(a / b);
}

/** int() de Python : troncature vers zéro. */
export function trunc(x) {
  return Math.trunc(x);
}

function groupThousands(n) {
  return String(n).replace(/\B(?=(\d{3})+(?!\d))/g, " ");
}

/** 3750 -> "37,50 €" ; 125000 -> "1 250 €". */
export function formatEuros(cents) {
  cents = Math.trunc(cents);
  const sign = cents < 0 ? "-" : "";
  cents = Math.abs(cents);
  const euros = Math.floor(cents / 100);
  const rest = cents % 100;
  const txt = groupThousands(euros);
  if (rest) return `${sign}${txt},${String(rest).padStart(2, "0")} €`;
  return `${sign}${txt} €`;
}

const NUMBER_RE = /^[+-]?(\d+(_\d+)*\.?\d*|\.\d+)([eE][+-]?\d+)?$/;

/** "37,5", "37.50", "37 €" -> centimes ; null si la saisie n'est pas un nombre. */
export function parseEuros(text) {
  if (text === null || text === undefined) return null;
  let t = String(text).trim().replace(/€/g, "").replace(/[\s  ]/g, "");
  t = t.replace(/,/g, ".");
  if (!t || !NUMBER_RE.test(t)) return null;
  const value = Number(t.replace(/_/g, ""));
  if (!Number.isFinite(value)) return null;
  return pyRound(value * 100);
}

/** Durée en secondes -> "mm:ss,d". */
export function fmtTime(seconds) {
  if (seconds === null || seconds === undefined) return "—";
  seconds = Math.max(0, seconds);
  const m = Math.floor(seconds / 60);
  const s = seconds - m * 60;
  let sTxt = s.toFixed(1);
  if (sTxt.length < 4) sTxt = "0" + sTxt;
  return `${String(m).padStart(2, "0")}:${sTxt}`.replace(".", ",");
}

/** Nombre sans symbole : 3750 -> "37,50", 500 -> "5". */
export function fmt(valueCents) {
  const a = Math.abs(valueCents);
  const euros = Math.floor(a / 100);
  const rest = a % 100;
  const sign = valueCents < 0 ? "-" : "";
  return rest ? `${sign}${euros},${String(rest).padStart(2, "0")}` : `${sign}${euros}`;
}

/** Euros (ou entier) -> centimes. */
export function n(value) {
  return pyRound(value * 100);
}

/** Nombre avec virgule décimale, sans zéros inutiles (format {:g} de Python). */
export function numText(value) {
  return String(Number(value.toPrecision(6))).replace(".", ",");
}
