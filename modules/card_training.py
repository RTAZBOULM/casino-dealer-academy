"""Exercices de calcul avec les cartes (fiche de formation CCA).

On retire les 10, Valets, Dames et Rois d'un jeu de 52 cartes : il reste
36 cartes de l'As au 9, dont la somme vaut exactement 180.

- Exercice 1 : partir de 0 et additionner jusqu'à 180.
- Exercice 2 : partir de 180 et soustraire jusqu'à 0.
- Exercice 3 : enchaîner les deux.

Deux modes de contrôle :
- "chaque" : le total est demandé après chaque carte ;
- "surprise" : les cartes défilent et le total est demandé à des moments
  imprévisibles (et toujours à la fin).
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from .cards import SUITS, Card

TARGET = 180

EXERCISES = {
    "ex1": "Exercice 1 : 0 → 180",
    "ex2": "Exercice 2 : 180 → 0",
    "ex3": "Exercice 3 : 0 → 180 → 0",
}


def training_deck(rng: random.Random | None = None) -> list[Card]:
    """Les 36 cartes de l'As au 9, mélangées."""
    rng = rng or random.Random()
    deck = [Card(rank, suit) for suit in SUITS for rank in range(1, 10)]
    rng.shuffle(deck)
    return deck


@dataclass
class Step:
    card: Card
    op: str            # "+" ou "-"
    before: int        # total avant la carte
    after: int         # total attendu après la carte
    checkpoint: bool   # le total est-il demandé à cette étape ?


@dataclass
class CheckResult:
    correct: bool
    expected: int
    given: int | None
    explanation: str


@dataclass
class CardExercise:
    """Déroulé d'un essai d'exercice de cartes."""
    exercise: str = "ex1"
    mode: str = "chaque"           # "chaque" ou "surprise"
    rng: random.Random = field(default_factory=random.Random)
    length: int | None = None       # pour l'examen : nombre de cartes limité

    def __post_init__(self):
        self.steps: list[Step] = []
        if self.exercise == "ex1":
            self._add_phase(0, "+")
        elif self.exercise == "ex2":
            self._add_phase(TARGET, "-")
        elif self.exercise == "ex3":
            self._add_phase(0, "+")
            self._add_phase(TARGET, "-")
        else:
            raise ValueError(f"Exercice inconnu : {self.exercise}")
        if self.length:
            self.steps = self.steps[: self.length]
        self._place_checkpoints()
        self.index = 0
        self.errors = 0
        self.finished = False
        self.failed = False

    # ------------------------------------------------------------ construction
    def _add_phase(self, start: int, op: str) -> None:
        total = start
        for card in training_deck(self.rng):
            before = total
            total = total + card.pip_value if op == "+" else total - card.pip_value
            self.steps.append(Step(card, op, before, total, True))

    def _place_checkpoints(self) -> None:
        if self.mode == "chaque":
            return
        # Mode surprise : environ un contrôle toutes les 4 à 8 cartes.
        for s in self.steps:
            s.checkpoint = False
        i = self.rng.randint(3, 7)
        while i < len(self.steps):
            self.steps[i].checkpoint = True
            i += self.rng.randint(4, 8)
        self.steps[-1].checkpoint = True
        # Fin de la phase montante de l'exercice 3 : on vérifie 180.
        if self.exercise == "ex3" and not self.length:
            self.steps[35].checkpoint = True

    # --------------------------------------------------------------- déroulé
    @property
    def start_total(self) -> int:
        return self.steps[0].before

    @property
    def current(self) -> Step | None:
        if self.index >= len(self.steps):
            return None
        return self.steps[self.index]

    @property
    def cards_total(self) -> int:
        return len(self.steps)

    def advance(self) -> None:
        """Passe à la carte suivante sans saisie (mode surprise)."""
        step = self.current
        if step is None:
            return
        if step.checkpoint:
            raise RuntimeError("Une saisie est attendue sur cette carte.")
        self.index += 1

    def submit(self, answer: int | None) -> CheckResult:
        """Vérifie le total saisi pour la carte courante."""
        step = self.current
        if step is None:
            raise RuntimeError("Exercice terminé.")
        ok = answer is not None and answer == step.after
        if self.mode == "chaque" or self.index == 0:
            detail = f"{step.before} {step.op} {step.card.pip_value} = {step.after}"
        else:
            detail = f"le total exact après cette carte est {step.after}"
        if ok:
            expl = f"Exact : {detail}."
            self.index += 1
            if self.index >= len(self.steps):
                self.finished = True
        else:
            self.errors += 1
            self.failed = True
            self.finished = True
            given = "rien" if answer is None else str(answer)
            expl = f"Erreur : {detail}, tu as écrit {given}. Recommence l'exercice !"
        return CheckResult(ok, step.after, answer, expl)

    @property
    def success(self) -> bool:
        return self.finished and not self.failed
