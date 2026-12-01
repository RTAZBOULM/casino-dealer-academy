"""Entraînement au calcul mental du croupier.

Niveaux :
1. Additions d'entiers (sommes de cartes, de mises).
2. Soustractions et calculs en euros.
3. Demi-euros (0,50) et multiplications de paiement (1:1, 3:2, 6:5).
4. Enchaînements de plusieurs opérations.
"""
from __future__ import annotations

import random

from config import format_euros

from .questions import Question, fmt, n

LEVELS = {
    1: "1 · Additions",
    2: "2 · Soustractions, euros",
    3: "3 · Demi-euros, paiements",
    4: "4 · Enchaînements",
}
SERIES_LENGTH = 10


def _level1(rng: random.Random) -> Question:
    if rng.random() < 0.5:
        a, b = rng.randint(11, 99), rng.randint(2, 99)
        return Question(f"{a} + {b} = ?", n(a + b), f"{a} + {b} = {a + b}")
    nums = [rng.randint(2, 30) for _ in range(3)]
    s = sum(nums)
    txt = " + ".join(map(str, nums))
    return Question(f"{txt} = ?", n(s), f"{txt} = {s}")


def _level2(rng: random.Random) -> Question:
    kind = rng.choice(["sub", "sub", "money_add", "money_sub"])
    if kind == "sub":
        a = rng.randint(60, 250)
        b = rng.randint(7, a - 5)
        return Question(f"{a} − {b} = ?", n(a - b), f"{a} − {b} = {a - b}")
    if kind == "money_add":
        a, b = rng.choice([5, 10, 15, 20, 25, 35, 40, 75]), rng.choice([10, 25, 50, 60, 100, 125])
        return Question(f"Un joueur mise {a} € puis ajoute {b} €. Mise totale ?",
                        n(a + b), f"{a} € + {b} € = {a + b} €", money=True)
    a = rng.choice([100, 150, 200, 250, 300, 500])
    b = rng.choice([15, 35, 45, 65, 85, 125, 175])
    return Question(f"Un joueur a {a} € de jetons et perd {b} €. Combien lui reste-t-il ?",
                    n(a - b), f"{a} € − {b} € = {a - b} €", money=True)


def _level3(rng: random.Random) -> Question:
    kind = rng.choice(["half_add", "half_sub", "bj32", "bj32", "bj65", "double"])
    if kind == "half_add":
        a, b = n(rng.randint(5, 80) + 0.5), n(rng.randint(3, 60) + 0.5 * rng.randint(0, 1))
        return Question(f"{fmt(a)} € + {fmt(b)} € = ?", a + b,
                        f"{fmt(a)} + {fmt(b)} = {fmt(a + b)}", money=True)
    if kind == "half_sub":
        a = n(rng.randint(60, 200) + 0.5 * rng.randint(0, 1))
        b = n(rng.randint(5, 50) + 0.5)
        return Question(f"{fmt(a)} € − {fmt(b)} € = ?", a - b,
                        f"{fmt(a)} − {fmt(b)} = {fmt(a - b)}", money=True)
    if kind == "bj32":
        bet = rng.choice([5, 7, 9, 11, 13, 15, 17, 25, 35, 45, 55, 75, 85, 125])
        gain = n(bet) * 3 // 2
        return Question(f"Blackjack payé 3 contre 2 sur une mise de {bet} €. Gain ?",
                        gain, f"{bet} × 1,5 = {bet} + {fmt(n(bet) // 2)} = {format_euros(gain)}",
                        money=True)
    if kind == "bj65":
        bet = rng.choice([5, 10, 15, 20, 25, 30, 40, 50, 75, 100])
        gain = n(bet) * 6 // 5
        return Question(f"Blackjack payé 6 contre 5 sur une mise de {bet} €. Gain ?",
                        gain, f"{bet} × 6 ÷ 5 = {bet} × 1,2 = {format_euros(gain)}", money=True)
    bet = rng.choice([10, 15, 20, 25, 35, 40, 50, 75])
    return Question(f"Un joueur double sa mise de {bet} € et gagne (1:1). Gain total ?",
                    n(bet * 2), f"Mise doublée : {bet} × 2 = {bet * 2} €, payée 1:1 → {bet * 2} €",
                    money=True)


def _level4(rng: random.Random) -> Question:
    kind = rng.choice(["chain", "chain", "table"])
    if kind == "chain":
        a, b, c, d = (rng.randint(5, 60) for _ in range(4))
        total = a + b - c + d
        if total < 0:
            total = a + b + c + d
            return Question(f"{a} + {b} + {c} + {d} = ?", n(total), f"= {total}")
        return Question(f"{a} + {b} − {c} + {d} = ?", n(total),
                        f"{a} + {b} = {a + b} ; − {c} = {a + b - c} ; + {d} = {total}")
    bets = [rng.choice([10, 15, 20, 25, 40, 50]) for _ in range(3)]
    bj = rng.randrange(3)
    gains = [n(b) * 3 // 2 if i == bj else n(b) for i, b in enumerate(bets)]
    total = sum(gains)
    parts = ", ".join(
        f"joueur {i + 1} : {b} €" + (" (blackjack 3:2)" if i == bj else " (1:1)")
        for i, b in enumerate(bets))
    expl = " + ".join(format_euros(g) for g in gains) + f" = {format_euros(total)}"
    return Question(f"Trois gagnants — {parts}. Total à payer ?", total, expl, money=True)


GENERATORS = {1: _level1, 2: _level2, 3: _level3, 4: _level4}


def generate(level: int, rng: random.Random | None = None) -> Question:
    rng = rng or random.Random()
    q = GENERATORS[max(1, min(4, level))](rng)
    q.category = "mental"
    return q


def series(level: int, rng: random.Random | None = None,
           length: int = SERIES_LENGTH) -> list[Question]:
    rng = rng or random.Random()
    return [generate(level, rng) for _ in range(length)]
