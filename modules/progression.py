"""Système de progression : expérience (XP), grades, régularité et objectifs."""
from __future__ import annotations

from dataclasses import dataclass
from datetime import date, timedelta

from config import GRADES

# XP de base pour un exercice entièrement réussi, par module
BASE_XP = {
    "mental": 40,
    "multiplication": 40,
    "chips": 45,
    "cards": 80,
    "blackjack": 60,
    "exam": 150,
    "ranked": 100,
}


@dataclass
class GradeInfo:
    index: int
    name: str
    xp: int
    floor: int
    next_floor: int | None
    next_name: str | None

    @property
    def progress(self) -> float:
        """Avancement vers le grade suivant (0 à 1)."""
        if self.next_floor is None:
            return 1.0
        span = self.next_floor - self.floor
        return max(0.0, min(1.0, (self.xp - self.floor) / span))


def grade_for(xp: int) -> GradeInfo:
    idx = 0
    for i, (floor, _) in enumerate(GRADES):
        if xp >= floor:
            idx = i
    floor, name = GRADES[idx]
    if idx + 1 < len(GRADES):
        nf, nn = GRADES[idx + 1]
    else:
        nf, nn = None, None
    return GradeInfo(idx, name, xp, floor, nf, nn)


def day_streak(days: list[str], today: date | None = None) -> int:
    """Nombre de jours d'entraînement consécutifs jusqu'à aujourd'hui (ou hier)."""
    today = today or date.today()
    s = set(days)
    d = today if today.isoformat() in s else today - timedelta(days=1)
    streak = 0
    while d.isoformat() in s:
        streak += 1
        d -= timedelta(days=1)
    return streak


def compute_xp(module: str, correct: int, errors: int, duration: float = 0.0,
               target_time: float | None = None, best_streak: int = 0,
               days_streak: int = 0) -> int:
    """XP gagnée pour un essai.

    - base du module × exactitude ;
    - bonus de rapidité si le temps est sous le temps cible (jusqu'à +50 %) ;
    - bonus de série (réponses justes consécutives) ;
    - bonus de régularité (jours consécutifs, plafonné à 7 jours).
    """
    answers = correct + errors
    if answers == 0:
        return 0
    accuracy = correct / answers
    xp = BASE_XP.get(module, 40) * accuracy
    if target_time and duration and duration < target_time and accuracy >= 0.8:
        xp *= 1 + 0.5 * (1 - duration / target_time)
    xp += min(best_streak, 20)
    xp *= 1 + 0.05 * min(days_streak, 7)
    return int(round(xp))


def objectives(db) -> list[tuple[str, bool]]:
    """Objectifs de formation affichés dans le menu, cochés automatiquement."""
    def any_attempt(module, exercise=None, pred=lambda a: True):
        return any(pred(a) for a in db.attempts(module, exercise))

    def rate(module):
        rows = db.attempts(module)
        c = sum(r["correct"] for r in rows)
        e = sum(r["errors"] for r in rows)
        return c / (c + e) if c + e >= 20 else 0.0

    bj_clean = [a for a in db.attempts("blackjack") if a["errors"] == 0 and a["correct"] > 0]
    return [
        ("Réussir l'exercice 1 des cartes (0 → 180)", any_attempt("cards", "ex1", lambda a: a["success"])),
        ("Réussir l'exercice 3 sans erreur", any_attempt("cards", "ex3", lambda a: a["success"])),
        ("Exercice 3 en moins de 3 minutes",
         any_attempt("cards", "ex3", lambda a: a["success"] and a["duration"] < 180)),
        ("90 % de réussite aux tables de multiplication", rate("multiplication") >= 0.9),
        ("10 coups de blackjack sans faute", len(bj_clean) >= 10),
        ("Composer 20 montants en jetons", sum(a["correct"] for a in db.attempts("chips")) >= 20),
        ("Obtenir « Maîtrisé » à l'examen",
         any_attempt("exam", None, lambda a: a["details"].get("score", 0) >= 80)),
    ]
