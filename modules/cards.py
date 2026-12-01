"""Cartes à jouer, jeux et sabot.

Rangs : 1 = As, 2 à 10, 11 = Valet, 12 = Dame, 13 = Roi.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

SUITS = ["♠", "♥", "♦", "♣"]
SUIT_NAMES = {"♠": "pique", "♥": "cœur", "♦": "carreau", "♣": "trèfle"}
RED_SUITS = {"♥", "♦"}
RANK_LABELS = {1: "A", 11: "V", 12: "D", 13: "R"}
RANK_NAMES = {1: "As", 11: "Valet", 12: "Dame", 13: "Roi"}


@dataclass(frozen=True)
class Card:
    rank: int
    suit: str

    @property
    def label(self) -> str:
        """Indice imprimé dans les coins de la carte (A, 2..10, V, D, R)."""
        return RANK_LABELS.get(self.rank, str(self.rank))

    @property
    def name(self) -> str:
        return f"{RANK_NAMES.get(self.rank, str(self.rank))} de {SUIT_NAMES[self.suit]}"

    @property
    def is_red(self) -> bool:
        return self.suit in RED_SUITS

    @property
    def is_face(self) -> bool:
        return self.rank >= 11

    @property
    def pip_value(self) -> int:
        """Valeur pour l'exercice des cartes : As = 1, 2..9 = valeur faciale."""
        return self.rank

    @property
    def bj_value(self) -> int:
        """Valeur au blackjack : As = 1 (ou 11, géré par la main), figures = 10."""
        return min(self.rank, 10)

    def __str__(self) -> str:  # pragma: no cover - aide au débogage
        return f"{self.label}{self.suit}"


def full_deck() -> list[Card]:
    """Jeu complet de 52 cartes, non mélangé."""
    return [Card(rank, suit) for suit in SUITS for rank in range(1, 14)]


class Shoe:
    """Sabot de distribution contenant plusieurs jeux, avec carte de coupe."""

    def __init__(self, decks: int = 6, rng: random.Random | None = None,
                 penetration: float = 0.75):
        self.decks = max(1, int(decks))
        self.rng = rng or random.Random()
        self.penetration = penetration
        self.cards: list[Card] = []
        self.shuffle()

    def shuffle(self) -> None:
        self.cards = full_deck() * self.decks
        self.rng.shuffle(self.cards)
        self.cut_index = int(len(self.cards) * (1 - self.penetration))

    @property
    def needs_shuffle(self) -> bool:
        """Vrai quand la carte de coupe est atteinte."""
        return len(self.cards) <= self.cut_index

    def draw(self) -> Card:
        if not self.cards:
            self.shuffle()
        return self.cards.pop()

    def __len__(self) -> int:
        return len(self.cards)
