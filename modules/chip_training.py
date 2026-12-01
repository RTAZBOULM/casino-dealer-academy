"""Composition et décomposition de montants en jetons.

La composition « adaptée » est celle qui utilise le moins de jetons possible
(calculée par programmation dynamique : l'algorithme glouton ne suffit pas,
par exemple 40 € = 20 + 20 et non 25 + 10 + 5).
"""
from __future__ import annotations

import random
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

from config import CHIP_VALUES, format_euros

UNIT = 50  # plus petit jeton : 0,50 € = 50 centimes

LEVELS = {
    1: "1 · Ronds, jusqu'à 100 €",
    2: "2 · Entiers, jusqu'à 250 €",
    3: "3 · Avec 0,50, jusqu'à 600 €",
    4: "4 · Gros montants",
}
SERIES_LENGTH = 8
TOLERANCE = 2  # nombre de jetons au-delà de l'optimal toléré sans remarque


@lru_cache(maxsize=4096)
def optimal_composition(amount: int, values: tuple[int, ...] = tuple(CHIP_VALUES)) -> dict[int, int]:
    """Composition avec le minimum de jetons (à égalité, les plus gros jetons).

    `amount` est en centimes et doit être un multiple de 50.
    Renvoie {valeur: nombre}. Lève ValueError si le montant est impossible.
    """
    if amount < 0 or amount % UNIT:
        raise ValueError(f"Montant impossible à composer : {amount}")
    if amount == 0:
        return {}
    # Les gros montants : on sort d'abord les plaques de 500 tant que le reste
    # dépasse largement 500 €, pour garder le calcul rapide.
    big = max(values)
    head = 0
    while amount - head * big > 2 * big:
        head += 1
    rest = amount - head * big
    units = rest // UNIT
    coin_units = sorted((v // UNIT for v in values), reverse=True)
    INF = 10 ** 9
    best = [0] + [INF] * units
    choice = [0] * (units + 1)
    for u in range(1, units + 1):
        for c in coin_units:  # du plus gros au plus petit : départage en faveur des gros
            if c <= u and best[u - c] + 1 < best[u]:
                best[u] = best[u - c] + 1
                choice[u] = c
    result: Counter[int] = Counter()
    if head:
        result[big] += head
    u = units
    while u > 0:
        c = choice[u]
        result[c * UNIT] += 1
        u -= c
    return dict(sorted(result.items(), reverse=True))


def total(chips) -> int:
    """Total en centimes d'une liste de jetons ou d'un dict {valeur: nombre}."""
    if isinstance(chips, dict):
        return sum(v * k for v, k in chips.items())
    return sum(chips)


def count(chips) -> int:
    if isinstance(chips, dict):
        return sum(chips.values())
    return len(chips)


def describe(chips) -> str:
    """'1 × 100 € + 2 × 25 €' à partir d'une liste ou d'un dict."""
    if not isinstance(chips, dict):
        chips = dict(Counter(chips))
    if not chips:
        return "aucun jeton"
    parts = [f"{k} × {format_euros(v)}" for v, k in sorted(chips.items(), reverse=True) if k]
    return " + ".join(parts)


@dataclass
class PaymentCheck:
    exact: bool            # le montant est-il exact ?
    adapted: bool          # les jetons sont-ils adaptés (pas trop nombreux) ?
    given_total: int
    target: int
    given_count: int
    optimal_count: int
    optimal: dict
    message: str

    @property
    def ok(self) -> bool:
        return self.exact


def check_payment(target: int, given: list[int], tolerance: int = TOLERANCE) -> PaymentCheck:
    """Compare les jetons donnés au montant à payer et explique les erreurs."""
    given_total = total(given)
    opt = optimal_composition(target) if target % UNIT == 0 else {}
    opt_count = count(opt)
    exact = given_total == target
    adapted = exact and len(given) <= opt_count + tolerance
    if not exact:
        diff = given_total - target
        if not given:
            msg = f"Paiement incomplet : aucun jeton. Il fallait payer {format_euros(target)}."
        elif diff < 0:
            msg = (f"Paiement incomplet : {format_euros(given_total)} donnés au lieu de "
                   f"{format_euros(target)} (il manque {format_euros(-diff)}).")
        else:
            msg = (f"Trop payé : {format_euros(given_total)} donnés au lieu de "
                   f"{format_euros(target)} ({format_euros(diff)} de trop).")
        msg += f" Composition conseillée : {describe(opt)}."
    elif not adapted:
        msg = (f"Montant exact ({format_euros(target)}), mais {len(given)} jetons utilisés. "
               f"Plus rapide et plus lisible : {describe(opt)} ({opt_count} jetons).")
    elif len(given) > opt_count:
        msg = (f"Exact ! {format_euros(target)}. Possible aussi en {opt_count} jetons : "
               f"{describe(opt)}.")
    else:
        msg = f"Parfait : {format_euros(target)} en {len(given)} jeton(s)."
    return PaymentCheck(exact, adapted, given_total, target, len(given), opt_count, opt, msg)


def random_amount(level: int, rng: random.Random | None = None) -> int:
    """Montant à composer (centimes) selon le niveau."""
    rng = rng or random.Random()
    level = max(1, min(4, level))
    if level == 1:
        return rng.randint(1, 20) * 500
    if level == 2:
        return rng.randint(6, 250) * 100
    if level == 3:
        return rng.randint(20, 1200) * UNIT
    return rng.randint(1000, 5000) * UNIT


def random_stack(level: int, rng: random.Random | None = None) -> list[int]:
    """Pile de jetons à décompter (mode décomposition)."""
    rng = rng or random.Random()
    level = max(1, min(4, level))
    pools = {
        1: [100, 500, 1000, 2500],
        2: [100, 200, 500, 1000, 2000, 2500, 5000],
        3: [50, 100, 200, 500, 1000, 2000, 2500, 5000, 10000],
        4: CHIP_VALUES,
    }
    size = {1: (3, 5), 2: (4, 7), 3: (5, 9), 4: (6, 12)}[level]
    stack = [rng.choice(pools[level]) for _ in range(rng.randint(*size))]
    return sorted(stack, reverse=True)
