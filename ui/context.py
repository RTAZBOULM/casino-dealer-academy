"""Contexte partagé par tous les écrans : base de données, sons, règles, XP."""
from __future__ import annotations

from datetime import date

from PySide6.QtCore import QObject, Signal

from database import Database
from modules.blackjack import BlackjackRules
from modules.progression import compute_xp, day_streak, grade_for
from modules.ranked import MatchResult, RankedState, apply_match

from .sound import SoundPlayer


class AppContext(QObject):
    xp_changed = Signal()
    grade_up = Signal(str)
    rules_changed = Signal()
    # (type, libellé) : "promotion", "retrogradation" ou "placement"
    rank_changed = Signal(str, str)

    def __init__(self, db: Database):
        super().__init__()
        self.db = db
        self.settings = db.settings()
        self.sound = SoundPlayer(self.settings.get("sound", True))

    # -------------------------------------------------------------- règles
    def rules(self) -> BlackjackRules:
        return BlackjackRules.from_dict(self.db.rules())

    def save(self, settings: dict, rules: dict) -> None:
        self.settings = settings
        self.db.set("settings", settings)
        self.db.set("rules", rules)
        self.sound.enabled = settings.get("sound", True)
        self.rules_changed.emit()

    def speed(self) -> float:
        return float(self.settings.get("animation_speed", 1.0))

    # ------------------------------------------------------------ résultats
    def days_streak(self) -> int:
        return day_streak(self.db.practice_days())

    def record(self, module: str, exercise: str = "", level: int = 1, duration: float = 0.0,
               correct: int = 0, errors: int = 0, success: bool = False,
               best_streak: int = 0, target_time: float | None = None,
               details: dict | None = None) -> int:
        """Enregistre un essai, calcule l'XP gagnée et signale une promotion."""
        before = grade_for(self.db.total_xp())
        days = self.db.practice_days()
        today = date.today().isoformat()
        streak = day_streak(days + ([today] if today not in days else []))
        xp = compute_xp(module, correct, errors, duration, target_time, best_streak, streak)
        self.db.add_attempt(module, exercise, level, duration, correct, errors, success, xp,
                            details)
        after = grade_for(self.db.total_xp())
        self.xp_changed.emit()
        if after.index > before.index:
            self.sound.play("levelup")
            self.grade_up.emit(after.name)
        return xp

    # ------------------------------------------------------- classement
    def ranked_state(self) -> RankedState:
        return RankedState.from_dict(self.db.get("ranked", None))

    def record_ranked(self, score: int, duration: float, correct: int, errors: int,
                      details: dict | None = None) -> tuple[MatchResult, int]:
        """Applique une partie classée au rang, l'enregistre et renvoie (résultat, XP)."""
        state = self.ranked_state()
        res = apply_match(state, score)
        self.db.set("ranked", state.to_dict())
        info = {"score": score, "rp": res.new_rp, "delta": res.delta, "won": res.won,
                **(details or {})}
        xp = self.record("ranked", "classee", 1, duration, correct, errors, res.won,
                         details=info)
        if res.placement_done:
            self.sound.play("levelup")
            self.rank_changed.emit("placement", res.new_rank.label)
        elif res.promoted:
            self.sound.play("levelup")
            self.rank_changed.emit("promotion", res.new_rank.label)
        elif res.demoted:
            self.rank_changed.emit("retrogradation", res.new_rank.label)
        return res, xp
