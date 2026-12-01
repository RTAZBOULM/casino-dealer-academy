"""Examen de fin de formation : questions mélangées en temps limité.

Types de questions (champ `extra["type"]`) :
- "number" : réponse saisie au clavier ;
- "cards"  : une série de cartes défile, puis on saisit le total ;
- "stack"  : une pile de jetons s'affiche, on annonce sa valeur ;
- "chips"  : il faut composer le montant avec le rack de jetons.
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from config import format_euros

from . import mental_math, multiplication
from .blackjack import BlackjackRules, Hand, resolve
from .card_training import training_deck
from .cards import SUITS, Card
from .chip_training import describe, random_amount, random_stack, total
from .questions import Question, n

DURATION = 12 * 60            # secondes
QUESTION_COUNT = 25

CATEGORY_NAMES = {
    "mental": "Calcul mental",
    "cards": "Addition / soustraction des cartes",
    "multiplication": "Tables de multiplication",
    "roulette": "Paiements à la roulette",
    "blackjack": "Paiements au blackjack",
    "chips": "Composition des jetons",
    "multi": "Gestion de plusieurs joueurs",
}

# Nombre de questions par catégorie (total 25)
PLAN = [("mental", 4), ("cards", 3), ("multiplication", 4), ("roulette", 3),
        ("blackjack", 4), ("chips", 4), ("multi", 3)]

VERDICTS = [(80, "Maîtrisé"), (50, "En progression"), (0, "Insuffisant")]


def verdict(score: float) -> str:
    for floor, name in VERDICTS:
        if score >= floor:
            return name
    return "Insuffisant"


# ------------------------------------------------------------- générateurs
def _cards_question(rng: random.Random) -> Question:
    cards = training_deck(rng)[: rng.randint(6, 9)]
    if rng.random() < 0.5:
        s = sum(c.pip_value for c in cards)
        q = Question("Additionnez les cartes à partir de 0. Total ?", n(s),
                     " + ".join(str(c.pip_value) for c in cards) + f" = {s}", "cards")
    else:
        start = 180
        s = start - sum(c.pip_value for c in cards)
        q = Question("Partez de 180 et soustrayez les cartes. Résultat ?", n(s),
                     "180 − " + " − ".join(str(c.pip_value) for c in cards) + f" = {s}", "cards")
    q.extra = {"type": "cards", "cards": cards}
    return q


def _random_hand(rng: random.Random, target: str) -> Hand:
    ranks = {"bj": [(1, 13)], "20": [(10, 13), (12, 13)], "19": [(10, 9), (13, 9)],
             "18": [(10, 8), (9, 9)], "17": [(10, 7), (12, 7)]}
    r1, r2 = rng.choice(ranks[target])
    return Hand(cards=[Card(r1, rng.choice(SUITS)), Card(r2, rng.choice(SUITS))])


def _blackjack_question(rng: random.Random, rules: BlackjackRules) -> Question:
    bet = rng.choice([5, 10, 15, 20, 25, 35, 40, 50, 75, 100])
    kind = rng.choice(["bj", "win", "win", "double", "dealer_bj"])
    player = _random_hand(rng, "bj" if kind == "bj" else "20")
    dealer = _random_hand(rng, "bj" if kind == "dealer_bj" else rng.choice(["18", "19", "17"]))
    player.bet = n(bet)
    if kind == "double":
        player.bet *= 2
        player.doubled = True
        player.cards = [Card(5, "♠"), Card(6, "♥"), Card(9, "♦")]
    out = resolve(player, dealer, rules)
    desc = {
        "bj": f"Le joueur a misé {bet} € et obtient un blackjack. Le croupier fait {dealer.total}.",
        "win": f"Le joueur a misé {bet} € et fait 20. Le croupier fait {dealer.total}.",
        "double": f"Le joueur a misé {bet} €, double, et fait 20. Le croupier fait {dealer.total}.",
        "dealer_bj": f"Le joueur a misé {bet} € et fait 20. Le croupier a un blackjack.",
    }[kind]
    return Question(desc + " Combien payez-vous ? (0 si rien)", out.gain,
                    out.explanation, "blackjack", money=True, extra={"type": "number"})


def _multi_question(rng: random.Random, rules: BlackjackRules) -> Question:
    num, den = rules.bj_ratio
    k = rng.randint(2, 4)
    bets = [rng.choice([10, 15, 20, 25, 40, 50, 60, 100]) for _ in range(k)]
    bj_idx = rng.randrange(k) if rng.random() < 0.6 else -1
    gains = []
    parts = []
    for i, b in enumerate(bets):
        if i == bj_idx:
            g = n(b) * num // den
            g -= g % 50
            parts.append(f"box {i + 1} : {b} € (blackjack)")
        else:
            g = n(b)
            parts.append(f"box {i + 1} : {b} € (gagne 1:1)")
        gains.append(g)
    s = sum(gains)
    return Question(
        f"{k} joueurs gagnent — " + ", ".join(parts) +
        ". Montant total à sortir de votre rack ?",
        s, " + ".join(format_euros(g) for g in gains) + f" = {format_euros(s)}",
        "multi", money=True, extra={"type": "number"})


def _chips_question(rng: random.Random, compose: bool,
                    levels: list[int] | None = None) -> Question:
    levels = levels or [2, 3]
    if compose:
        amount = random_amount(rng.choice(levels), rng)
        from .chip_training import optimal_composition
        return Question(f"Composez {format_euros(amount)} avec les jetons du rack.", amount,
                        f"Par exemple : {describe(optimal_composition(amount))}.", "chips",
                        money=True, extra={"type": "chips"})
    stack = random_stack(rng.choice(levels), rng)
    s = total(stack)
    return Question("Quelle est la valeur totale de cette pile de jetons ?", s,
                    f"{describe(stack)} = {format_euros(s)}", "chips", money=True,
                    extra={"type": "stack", "stack": stack})


# Niveaux des générateurs utilisés par l'examen
EXAM_LEVELS = {"mental": [2, 3, 4], "multiplication": [2, 3, 4], "roulette": [1, 2, 3],
               "chips": [2, 3]}


def build_exam(rules: BlackjackRules | None = None,
               rng: random.Random | None = None,
               plan: list[tuple[str, int]] | None = None,
               levels: dict[str, list[int]] | None = None) -> list[Question]:
    """Questions mélangées selon `plan` (catégorie, nombre) et les niveaux `levels`."""
    rng = rng or random.Random()
    rules = rules or BlackjackRules()
    lv = {**EXAM_LEVELS, **(levels or {})}
    qs: list[Question] = []
    for cat, count in (plan or PLAN):
        for i in range(count):
            if cat == "mental":
                q = mental_math.generate(rng.choice(lv["mental"]), rng)
            elif cat == "cards":
                q = _cards_question(rng)
            elif cat == "multiplication":
                q = multiplication.generate(rng.choice(lv["multiplication"]), rng)
                q.time_limit = None
            elif cat == "roulette":
                q = multiplication.generate_roulette(rng.choice(lv["roulette"]), rng)
            elif cat == "blackjack":
                q = _blackjack_question(rng, rules)
            elif cat == "chips":
                q = _chips_question(rng, compose=(i % 2 == 0), levels=lv["chips"])
            else:
                q = _multi_question(rng, rules)
            q.category = cat
            q.extra.setdefault("type", "number")
            qs.append(q)
    rng.shuffle(qs)
    return qs


# ------------------------------------------------------------------ bilan
@dataclass
class AnswerRecord:
    category: str
    correct: bool
    duration: float


@dataclass
class ExamReport:
    score: int
    total_time: float
    correct: int
    errors: int
    unanswered: int
    avg_time: float
    verdict: str
    by_category: dict = field(default_factory=dict)   # cat -> (justes, total)
    strengths: list[str] = field(default_factory=list)
    weaknesses: list[str] = field(default_factory=list)


def build_report(records: list[AnswerRecord], total_questions: int,
                 total_time: float) -> ExamReport:
    correct = sum(r.correct for r in records)
    errors = sum(not r.correct for r in records)
    unanswered = max(0, total_questions - len(records))
    score = round(correct / total_questions * 100) if total_questions else 0
    avg = sum(r.duration for r in records) / len(records) if records else 0.0
    by_cat: dict[str, list[int]] = {}
    for r in records:
        c = by_cat.setdefault(r.category, [0, 0])
        c[0] += int(r.correct)
        c[1] += 1
    strengths, weaknesses = [], []
    for cat, (ok, tot) in sorted(by_cat.items()):
        name = CATEGORY_NAMES.get(cat, cat)
        if tot and ok / tot >= 0.8:
            strengths.append(f"{name} ({ok}/{tot})")
        elif tot and ok / tot < 0.6:
            weaknesses.append(f"{name} ({ok}/{tot})")
    if unanswered:
        weaknesses.append(f"Rapidité : {unanswered} question(s) sans réponse dans le temps")
    return ExamReport(score, total_time, correct, errors, unanswered, avg, verdict(score),
                      {k: tuple(v) for k, v in by_cat.items()}, strengths, weaknesses)
