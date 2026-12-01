"""Parties classées : rangs à paliers (Cuivre → Champion) et points de rang (PR).

Chaque rang compte 5 divisions (V à I) de 100 PR. Une partie gagnée (≥ 60 %)
rapporte des PR, une partie perdue en retire. Les 5 premières parties servent
au placement. Après une montée dans un nouveau rang, une protection empêche de
redescendre sous ce rang pendant 2 parties.
"""
from __future__ import annotations

from dataclasses import asdict, dataclass, field

TIERS: list[tuple[str, str]] = [
    ("Cuivre", "#C0653A"),
    ("Bronze", "#B08D57"),
    ("Argent", "#C9CED6"),
    ("Or", "#E3B53B"),
    ("Platine", "#5FC9C4"),
    ("Émeraude", "#2FBF71"),
    ("Diamant", "#8FA8FF"),
]
CHAMPION = ("Champion", "#E8456B")
ROMAN = ["V", "IV", "III", "II", "I"]

DIVISIONS = 5
DIVISION_RP = 100
TIER_RP = DIVISIONS * DIVISION_RP              # 500 PR par rang
CHAMPION_RP = len(TIERS) * TIER_RP             # 3 500 PR

WIN_SCORE = 60            # score minimal (sur 100) pour gagner une partie
PLACEMENT_MATCHES = 5
PLACEMENT_CAP = 2000      # le placement ne peut pas dépasser Platine V
SHIELD_MATCHES = 2

# Composition d'une partie classée (catégories de l'examen), 12 questions
RANKED_PLAN = [("mental", 2), ("cards", 2), ("multiplication", 2), ("roulette", 2),
               ("blackjack", 2), ("chips", 1), ("multi", 1)]
RANKED_QUESTIONS = sum(c for _, c in RANKED_PLAN)


# ------------------------------------------------------------------ rangs
@dataclass
class RankInfo:
    tier: int                 # 0 = Cuivre … 6 = Diamant, 7 = Champion
    name: str                 # « Or »
    division: int | None      # 0 = V … 4 = I ; None pour Champion
    label: str                # « Or III »
    color: str
    rp: int
    floor: int                # PR du bas de la division
    next_floor: int | None
    next_label: str | None

    @property
    def roman(self) -> str:
        return "" if self.division is None else ROMAN[self.division]

    @property
    def progress(self) -> float:
        if self.next_floor is None:
            return 1.0
        return max(0.0, min(1.0, (self.rp - self.floor) / (self.next_floor - self.floor)))

    @property
    def step(self) -> int:
        """Numéro de division global (0 = Cuivre V … 35 = Champion)."""
        return min(self.rp, CHAMPION_RP) // DIVISION_RP


def rank_for(rp: int) -> RankInfo:
    rp = max(0, int(rp))
    if rp >= CHAMPION_RP:
        name, color = CHAMPION
        return RankInfo(len(TIERS), name, None, name, color, rp, CHAMPION_RP, None, None)
    d = rp // DIVISION_RP
    tier, div = divmod(d, DIVISIONS)
    name, color = TIERS[tier]
    floor = d * DIVISION_RP
    nf = floor + DIVISION_RP
    next_label = CHAMPION[0] if nf >= CHAMPION_RP else \
        f"{TIERS[nf // TIER_RP][0]} {ROMAN[(nf // DIVISION_RP) % DIVISIONS]}"
    return RankInfo(tier, name, div, f"{name} {ROMAN[div]}", color, rp, floor, nf, next_label)


def tier_floor(rank: RankInfo) -> int:
    return rank.tier * TIER_RP


# ----------------------------------------------------------- difficulté
@dataclass
class Band:
    name: str
    duration: int                     # secondes pour la partie
    levels: dict[str, list[int]]      # niveaux des générateurs de questions


BANDS = [
    Band("Facile", 300, {"mental": [1, 2], "multiplication": [1, 2], "roulette": [1],
                         "chips": [1, 2]}),
    Band("Moyen", 240, {"mental": [2, 3], "multiplication": [2, 3], "roulette": [1, 2],
                        "chips": [2, 3]}),
    Band("Difficile", 210, {"mental": [3, 4], "multiplication": [3, 4], "roulette": [2, 3],
                            "chips": [3, 4]}),
]


def band_for(rp: int, placed: bool = True) -> Band:
    if not placed:
        return BANDS[1]
    tier = rank_for(rp).tier
    return BANDS[0] if tier <= 1 else BANDS[1] if tier <= 3 else BANDS[2]


# ------------------------------------------------------------------ points
def rp_delta(score: int, win_streak: int = 0) -> int:
    """PR gagnés (positif) ou perdus (négatif) pour un score sur 100.

    `win_streak` : victoires d'affilée AVANT cette partie.
    """
    score = max(0, min(100, int(score)))
    if score >= WIN_SCORE:
        return 20 + (score - WIN_SCORE) // 4 + min(2 * win_streak, 6)
    return -(15 + (WIN_SCORE - score) // 4)


def placement_rp(scores: list[int]) -> int:
    if not scores:
        return 0
    avg = sum(scores) / len(scores)
    return min(PLACEMENT_CAP, int(round(avg * 20)))


# ------------------------------------------------------------------- état
@dataclass
class RankedState:
    rp: int = 0
    matches: int = 0
    wins: int = 0
    losses: int = 0
    streak: int = 0                    # victoires d'affilée
    best_rp: int = 0
    shield: int = 0                    # parties restantes sous protection
    placed: bool = False
    placement: list[int] = field(default_factory=list)

    def to_dict(self) -> dict:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict | None) -> "RankedState":
        d = d or {}
        known = {k: d[k] for k in cls.__dataclass_fields__ if k in d}
        st = cls(**known)
        st.placement = list(st.placement)
        return st

    @property
    def rank(self) -> RankInfo | None:
        return rank_for(self.rp) if self.placed else None

    @property
    def best_rank(self) -> RankInfo | None:
        return rank_for(self.best_rp) if self.placed else None

    @property
    def label(self) -> str:
        if not self.placed:
            return f"Non classé · placement {len(self.placement)}/{PLACEMENT_MATCHES}"
        return self.rank.label

    @property
    def win_rate(self) -> float:
        return self.wins / self.matches * 100 if self.matches else 0.0


@dataclass
class MatchResult:
    score: int
    won: bool
    old_rp: int
    new_rp: int
    delta: int
    old_rank: RankInfo | None
    new_rank: RankInfo | None
    promoted: bool = False             # division gagnée
    demoted: bool = False              # division perdue
    tier_up: bool = False              # nouveau rang (métal)
    shielded: bool = False             # la protection a évité une descente
    placement_done: bool = False
    placement_count: int = 0


def apply_match(state: RankedState, score: int) -> MatchResult:
    """Applique le résultat d'une partie à `state` (modifié sur place)."""
    score = max(0, min(100, int(score)))
    won = score >= WIN_SCORE
    state.matches += 1
    if won:
        state.wins += 1
    else:
        state.losses += 1

    if not state.placed:
        state.placement.append(score)
        state.streak = state.streak + 1 if won else 0
        done = len(state.placement) >= PLACEMENT_MATCHES
        if done:
            state.placed = True
            state.rp = placement_rp(state.placement)
            state.best_rp = state.rp
            state.shield = 0
        return MatchResult(score, won, 0, state.rp, 0, None, state.rank,
                           placement_done=done, placement_count=len(state.placement))

    old_rp = state.rp
    old = rank_for(old_rp)
    delta = rp_delta(score, state.streak)
    new_rp = max(0, old_rp + delta)
    shielded = False
    if state.shield > 0:
        if delta < 0 and new_rp < tier_floor(old):
            new_rp = tier_floor(old)
            shielded = True
        state.shield -= 1
    new = rank_for(new_rp)
    state.rp = new_rp
    state.streak = state.streak + 1 if won else 0
    state.best_rp = max(state.best_rp, new_rp)
    tier_up = new.tier > old.tier
    if tier_up:
        state.shield = SHIELD_MATCHES
    return MatchResult(score, won, old_rp, new_rp, new_rp - old_rp, old, new,
                       promoted=new.step > old.step, demoted=new.step < old.step,
                       tier_up=tier_up, shielded=shielded)
