// Question générique à réponse numérique (port de modules/questions.py).
import { formatEuros, parseEuros, numText } from "../core/num.js";
export { n, fmt } from "../core/num.js";

export class Question {
  constructor(prompt, answer, explanation, opts = {}) {
    this.prompt = prompt;
    this.answer = answer; // centimes
    this.explanation = explanation;
    this.category = opts.category ?? "mental";
    this.money = opts.money ?? false;
    this.time_limit = opts.time_limit ?? null;
    this.extra = opts.extra ?? {};
  }

  answerText() {
    if (this.money) return formatEuros(this.answer);
    return numText(this.answer / 100);
  }

  check(text) {
    return parseEuros(text) === this.answer;
  }
}
