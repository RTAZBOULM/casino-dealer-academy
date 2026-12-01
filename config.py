"""Configuration générale de CASINO DEALER ACADEMY.

Toutes les constantes partagées (couleurs, jetons, grades, règles par défaut,
chemins) sont regroupées ici. Les montants d'argent sont toujours exprimés en
CENTIMES (entiers) dans la logique, afin d'éviter les erreurs d'arrondi des
nombres flottants : 37,50 € s'écrit 3750.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

# --------------------------------------------------------------------------
# Identité du logiciel
# --------------------------------------------------------------------------
APP_NAME = "CASINO DEALER ACADEMY"
APP_SLOGAN = "La précision du calcul, la maîtrise du jeu."
APP_VERSION = "1.0"

# --------------------------------------------------------------------------
# Chemins
# --------------------------------------------------------------------------
BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
ASSETS_DIR = BASE_DIR / "assets"
SOUNDS_DIR = ASSETS_DIR / "sounds"
DB_PATH = DATA_DIR / "academy.db"

# --------------------------------------------------------------------------
# Palette (fond sombre, touches dorées et orange)
# --------------------------------------------------------------------------
COLORS = {
    "bg": "#0E1311",            # fond général, presque noir teinté vert
    "bg_panel": "#151C19",      # panneaux
    "bg_panel_2": "#1B2420",    # panneaux surélevés
    "border": "#2A3530",
    "gold": "#D4AF37",
    "gold_light": "#F1D37A",
    "gold_dark": "#9C7C1E",
    "orange": "#F28C28",
    "text": "#ECE6D6",
    "text_dim": "#9AA39E",
    "ok": "#3FBF7F",
    "ko": "#E0524A",
    "felt": "#0F5A36",          # tapis
    "felt_dark": "#083A22",
    "felt_line": "#E8D28A",
}

# --------------------------------------------------------------------------
# Jetons : valeur en centimes -> (libellé, couleur principale, couleur des
# inserts, couleur du texte)
# --------------------------------------------------------------------------
@dataclass(frozen=True)
class ChipSpec:
    value: int          # centimes
    label: str          # texte imprimé sur le jeton
    color: str
    accent: str
    text: str


CHIPS: list[ChipSpec] = [
    ChipSpec(50, "0,50", "#B9BEC4", "#5B6470", "#1D2329"),
    ChipSpec(100, "1", "#F4F1E8", "#2B6CB0", "#1B2A3A"),
    ChipSpec(200, "2", "#E8C547", "#7A5A0E", "#2A2108"),
    ChipSpec(500, "5", "#C62828", "#F5F5F5", "#FFFFFF"),
    ChipSpec(1000, "10", "#1E5BB8", "#F5F5F5", "#FFFFFF"),
    ChipSpec(2000, "20", "#E67E22", "#FFF3E0", "#FFFFFF"),
    ChipSpec(2500, "25", "#2E8B57", "#F5F5F5", "#FFFFFF"),
    ChipSpec(5000, "50", "#E58FB5", "#5A1F3B", "#3A0F24"),
    ChipSpec(10000, "100", "#1A1A1A", "#D4AF37", "#F1D37A"),
    ChipSpec(50000, "500", "#6A1B9A", "#F1D37A", "#FFFFFF"),
]
CHIP_VALUES: list[int] = [c.value for c in CHIPS]
CHIP_BY_VALUE: dict[int, ChipSpec] = {c.value: c for c in CHIPS}

# --------------------------------------------------------------------------
# Grades et expérience
# --------------------------------------------------------------------------
GRADES: list[tuple[int, str]] = [
    (0, "Débutant"),
    (500, "Apprenti croupier"),
    (1500, "Croupier junior"),
    (3500, "Croupier confirmé"),
    (7000, "Croupier expert"),
]

# Noms des modules (clé technique -> nom affiché)
MODULES = {
    "mental": "Calcul mental",
    "blackjack": "Simulateur blackjack",
    "chips": "Distribution des jetons",
    "multiplication": "Tables de multiplication",
    "cards": "Exercices avec les cartes",
    "exam": "Mode examen",
    "ranked": "Partie classée",
}

# --------------------------------------------------------------------------
# Règles du blackjack par défaut (européennes, modifiables dans les réglages)
# --------------------------------------------------------------------------
DEFAULT_RULES = {
    "decks": 6,
    "blackjack_payout": "3:2",      # "3:2", "6:5" ou "1:1"
    "dealer_hits_soft17": False,     # False : le croupier reste sur tous les 17
    "european": True,                # True : pas de carte cachée (hole card)
    "push_rule": "rendue",           # "rendue" : mise rendue ; "perdue" : le croupier gagne
    "allow_double": True,
    "allow_split": True,
}

DEFAULT_SETTINGS = {
    "sound": True,
    "animation_speed": 1.0,          # 0.5 rapide, 1 normal, 1.5 lent
    "bj_players": 4,
}

PAYOUT_LABELS = {"3:2": "3 CONTRE 2", "6:5": "6 CONTRE 5", "1:1": "1 CONTRE 1"}


def format_euros(cents: int) -> str:
    """Formate un montant en centimes au format français : 3750 -> '37,50 €'."""
    sign = "-" if cents < 0 else ""
    cents = abs(int(cents))
    euros, rest = divmod(cents, 100)
    euros_txt = f"{euros:,}".replace(",", " ")
    if rest:
        return f"{sign}{euros_txt},{rest:02d} €"
    return f"{sign}{euros_txt} €"


def parse_euros(text: str) -> int | None:
    """Lit un montant saisi ('37,5', '37.50', '37 €') et renvoie des centimes.

    Renvoie None si la saisie n'est pas un nombre valide.
    """
    if text is None:
        return None
    t = text.strip().replace("€", "").replace(" ", "").replace(" ", "")
    t = t.replace(",", ".")
    if not t:
        return None
    try:
        value = float(t)
    except ValueError:
        return None
    return int(round(value * 100))
