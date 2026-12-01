"""Tables de multiplication du croupier : x5, x8, x11, x17, x35 (de x1 à x20).

Ces multiplicateurs correspondent aux paiements de la roulette :
plein 35:1, cheval 17:1, transversale pleine 11:1, carré 8:1, sixain 5:1.
"""
from __future__ import annotations

import random

from .questions import Question, n

MULTIPLIERS = [5, 8, 11, 17, 35]
FACTORS = list(range(1, 21))

LEVELS = {
    1: ("1 · x5 et x8", [5, 8], None),
    2: ("2 · x5, x8, x11", [5, 8, 11], None),
    3: ("3 · x17 et x35", [17, 35], None),
    4: ("4 · Toutes, 8 s max", MULTIPLIERS, 8.0),
}

ROULETTE_BETS = [
    ("plein", 35, "un numéro"),
    ("cheval", 17, "deux numéros"),
    ("transversale pleine", 11, "trois numéros"),
    ("carré", 8, "quatre numéros"),
    ("sixain", 5, "six numéros"),
]
ROULETTE_LEVELS = {
    1: "1 · Une mise, ≤ 10 €",
    2: "2 · Une mise, ≤ 20 €",
    3: "3 · Deux mises gagnantes",
}
SERIES_LENGTH = 15


def table() -> dict[int, list[int]]:
    """Tableau de référence : multiplicateur -> résultats de x1 à x20."""
    return {m: [m * f for f in FACTORS] for m in MULTIPLIERS}


def generate(level: int, rng: random.Random | None = None) -> Question:
    rng = rng or random.Random()
    _, mults, limit = LEVELS[max(1, min(4, level))]
    m = rng.choice(mults)
    f = rng.choice(FACTORS)
    a, b = (m, f) if rng.random() < 0.5 else (f, m)
    q = Question(f"{a} × {b} = ?", n(m * f), f"{a} × {b} = {m * f}",
                 category="multiplication", time_limit=limit)
    q.extra = {"mult": m, "factor": f}
    return q


def generate_roulette(level: int, rng: random.Random | None = None) -> Question:
    rng = rng or random.Random()
    level = max(1, min(3, level))
    if level < 3:
        name, mult, desc = rng.choice(ROULETTE_BETS)
        stake = rng.randint(1, 10) if level == 1 else rng.randint(1, 20)
        gain = stake * mult
        return Question(
            f"Un joueur mise {stake} € en {name} ({desc}) sur le numéro gagnant, "
            f"payé {mult}:1. Quel est son gain ?",
            n(gain),
            f"{stake} € × {mult} = {gain} € de gain (la mise de {stake} € reste au joueur).",
            category="roulette", money=True)
    (n1, m1, _), (n2, m2, _) = rng.sample(ROULETTE_BETS, 2)
    s1, s2 = rng.randint(1, 20), rng.randint(1, 20)
    gain = s1 * m1 + s2 * m2
    return Question(
        f"Le numéro sort. Le joueur gagne {s1} € en {n1} ({m1}:1) et {s2} € en {n2} ({m2}:1). "
        f"Gain total ?",
        n(gain), f"{s1} × {m1} = {s1 * m1} ; {s2} × {m2} = {s2 * m2} ; total {gain} €",
        category="roulette", money=True)


def series(level: int, roulette: bool = False, rng: random.Random | None = None,
           length: int = SERIES_LENGTH) -> list[Question]:
    rng = rng or random.Random()
    gen = generate_roulette if roulette else generate
    return [gen(level, rng) for _ in range(length)]
