"""Question générique à réponse numérique, partagée par plusieurs modules."""
from __future__ import annotations

from dataclasses import dataclass, field

from config import format_euros, parse_euros


@dataclass
class Question:
    prompt: str                 # énoncé affiché
    answer: int                 # réponse attendue, en centimes
    explanation: str            # correction pédagogique
    category: str = "mental"    # catégorie (pour l'examen et les statistiques)
    money: bool = False         # afficher la réponse en euros ?
    time_limit: float | None = None  # secondes, ou None
    extra: dict = field(default_factory=dict)

    def answer_text(self) -> str:
        if self.money:
            return format_euros(self.answer)
        return f"{self.answer / 100:g}".replace(".", ",")

    def check(self, text: str) -> bool:
        """Vrai si la saisie correspond à la réponse attendue."""
        return parse_euros(text) == self.answer


def n(value: float) -> int:
    """Convertit un nombre (euros ou entier) en centimes."""
    return int(round(value * 100))


def fmt(value_cents: int) -> str:
    """Nombre lisible sans symbole : 3750 -> '37,50', 500 -> '5'."""
    euros, rest = divmod(abs(value_cents), 100)
    sign = "-" if value_cents < 0 else ""
    return f"{sign}{euros},{rest:02d}" if rest else f"{sign}{euros}"
