"""Logique du blackjack côté croupier.

Ce module ne dépend pas de Qt : il calcule tout (valeur des mains, décisions
des joueurs virtuels, jeu du croupier, résultats, montants à payer).
L'écran de la table se contente de comparer les actions de l'apprenti
croupier aux résultats calculés ici.

Disposition (vue du croupier) : la box 1 (« première base ») est à la gauche
du croupier. Le croupier distribue de sa gauche vers sa droite (box 1 → 5) et
règle les mises de sa droite vers sa gauche (box 5 → 1).
"""
from __future__ import annotations

import random
from dataclasses import dataclass, field

from config import DEFAULT_RULES, format_euros

from .cards import Card, Shoe

PAYOUTS = {"3:2": (3, 2), "6:5": (6, 5), "1:1": (1, 1)}
PLAYER_NAMES = ["Hugo", "Léa", "Malik", "Chloé", "Victor"]

# ------------------------------------------------------------------ niveaux
LEVELS = {
    1: {"name": "Débutant", "players": 2, "bets": [500, 1000, 2000, 2500, 5000],
        "double": False, "split": False, "help": True, "time": None},
    2: {"name": "Intermédiaire", "players": 4,
        "bets": [500, 700, 1000, 1500, 2000, 2500, 3500, 4000, 5000, 7500, 10000],
        "double": True, "split": False, "help": True, "time": None},
    3: {"name": "Expert", "players": 5,
        "bets": [500, 900, 1100, 1500, 1700, 2500, 3500, 4500, 5500, 7500, 12500, 15000, 20000],
        "double": True, "split": True, "help": False, "time": 150},
}


# ------------------------------------------------------------------- règles
@dataclass
class BlackjackRules:
    decks: int = 6
    blackjack_payout: str = "3:2"
    dealer_hits_soft17: bool = False
    european: bool = True
    push_rule: str = "rendue"
    allow_double: bool = True
    allow_split: bool = True

    @classmethod
    def from_dict(cls, d: dict | None) -> "BlackjackRules":
        merged = dict(DEFAULT_RULES)
        merged.update(d or {})
        fields = cls.__dataclass_fields__
        return cls(**{k: v for k, v in merged.items() if k in fields})

    @property
    def bj_ratio(self) -> tuple[int, int]:
        return PAYOUTS.get(self.blackjack_payout, (3, 2))


# -------------------------------------------------------------------- mains
def hand_value(cards: list[Card]) -> tuple[int, bool]:
    """(total, soft) : soft est vrai si un As compte pour 11."""
    hard = sum(c.bj_value for c in cards)
    if any(c.rank == 1 for c in cards) and hard + 10 <= 21:
        return hard + 10, True
    return hard, False


@dataclass
class Hand:
    cards: list[Card] = field(default_factory=list)
    bet: int = 0                 # centimes
    doubled: bool = False
    from_split: bool = False
    stood: bool = False
    collected: bool = False      # mise déjà ramassée (main crevée)

    @property
    def total(self) -> int:
        return hand_value(self.cards)[0]

    @property
    def is_soft(self) -> bool:
        return hand_value(self.cards)[1]

    @property
    def is_blackjack(self) -> bool:
        return len(self.cards) == 2 and self.total == 21 and not self.from_split

    @property
    def is_bust(self) -> bool:
        return self.total > 21

    @property
    def is_pair(self) -> bool:
        return len(self.cards) == 2 and self.cards[0].bj_value == self.cards[1].bj_value

    @property
    def finished(self) -> bool:
        return self.stood or self.is_bust or self.total == 21 or self.doubled and len(self.cards) >= 3

    def label(self) -> str:
        """Annonce d'usage : 'Blackjack', '7/17', '15', 'Crevé (24)'."""
        if self.is_blackjack:
            return "Blackjack"
        t, soft = hand_value(self.cards)
        if t > 21:
            return f"Crevé ({t})"
        if soft and t < 21:
            return f"{t - 10}/{t}"
        return str(t)


def announcement_ok(text: str, hand: Hand) -> bool:
    """Vrai si l'annonce de l'apprenti correspond à la main.

    Pour une main souple (As compté 11), on accepte le total haut seul
    ('17') ou la double annonce ('7/17', '7 ou 17'). Pour un blackjack :
    'BJ', 'blackjack' ou '21'. Pour une main crevée : le total ou 'crevé'.
    """
    t = (text or "").strip().lower().replace(" ", "")
    if not t:
        return False
    total, soft = hand_value(hand.cards)
    if hand.is_blackjack:
        return t in {"bj", "blackjack", "black-jack", "21"}
    if total > 21:
        return t in {str(total), "crevé", "creve", "brûlé", "brule", "bust"}
    if t == str(total):
        return True
    if soft and total < 21:
        for sep in ("/", "ou", "-"):
            if t == f"{total - 10}{sep}{total}":
                return True
    return False


# ---------------------------------------------------------------- stratégie
def dealer_should_hit(hand: Hand, rules: BlackjackRules) -> bool:
    total, soft = hand_value(hand.cards)
    if total < 17:
        return True
    return total == 17 and soft and rules.dealer_hits_soft17


def basic_strategy(hand: Hand, up: Card, can_double: bool, can_split: bool) -> str:
    """Stratégie de base simplifiée (sabot, croupier reste à 17).

    Renvoie 'hit' (tirer), 'stand' (rester), 'double' ou 'split'.
    """
    d = up.bj_value if up.rank != 1 else 11
    total, soft = hand_value(hand.cards)
    two = len(hand.cards) == 2
    if can_split and two and hand.is_pair:
        v = hand.cards[0].bj_value
        if v in (1, 8):
            return "split"
        if v == 9 and d in (2, 3, 4, 5, 6, 8, 9):
            return "split"
        if v == 7 and d <= 7:
            return "split"
        if v == 6 and d <= 6:
            return "split"
        if v == 4 and d in (5, 6):
            return "split"
        if v in (2, 3) and d <= 7:
            return "split"
    dbl = can_double and two
    if soft:
        if total >= 19:
            return "stand"
        if total == 18:
            if dbl and 3 <= d <= 6:
                return "double"
            return "stand" if d in (2, 7, 8) else "hit"
        if total == 17:
            return "double" if dbl and 3 <= d <= 6 else "hit"
        if total in (15, 16):
            return "double" if dbl and 4 <= d <= 6 else "hit"
        return "double" if dbl and 5 <= d <= 6 else "hit"
    if total >= 17:
        return "stand"
    if 13 <= total <= 16:
        return "stand" if d <= 6 else "hit"
    if total == 12:
        return "stand" if 4 <= d <= 6 else "hit"
    if total == 11:
        return "double" if dbl and d <= 10 else "hit"
    if total == 10:
        return "double" if dbl and d <= 9 else "hit"
    if total == 9:
        return "double" if dbl and 3 <= d <= 6 else "hit"
    return "hit"


# ---------------------------------------------------------------- résultats
SETTLE_LABELS = {"payer": "Payer", "ramasser": "Ramasser", "egalite": "Égalité"}


@dataclass
class Outcome:
    kind: str        # 'blackjack', 'gagne', 'egalite', 'perd', 'creve'
    action: str      # action attendue du croupier : 'payer', 'ramasser', 'egalite'
    gain: int        # montant à payer en plus de la mise (centimes)
    explanation: str


def round_down_to_chip(cents: int) -> int:
    """Arrondi à la valeur payable inférieure (le plus petit jeton vaut 0,50 €)."""
    return cents - cents % 50


def resolve(hand: Hand, dealer: Hand, rules: BlackjackRules) -> Outcome:
    """Résultat d'une main de joueur face à la main du croupier."""
    bet = hand.bet
    bet_txt = format_euros(bet)
    if hand.is_bust:
        return Outcome("creve", "ramasser", 0,
                       f"Main crevée ({hand.total}) : la mise de {bet_txt} est perdue.")
    if hand.is_blackjack and dealer.is_blackjack:
        return Outcome("egalite", "egalite", 0,
                       "Blackjack contre blackjack : égalité, la mise est rendue.")
    if hand.is_blackjack:
        num, den = rules.bj_ratio
        exact = bet * num / den
        gain = round_down_to_chip(int(exact))
        expl = (f"Blackjack payé {num} contre {den} : {bet_txt} × {num} ÷ {den} = "
                f"{format_euros(gain)}")
        if gain != exact:
            expl += " (arrondi au jeton de 0,50 € inférieur)"
        return Outcome("blackjack", "payer", gain, expl + ".")
    if dealer.is_blackjack:
        extra = " (mise doublée comprise)" if hand.doubled else ""
        return Outcome("perd", "ramasser", 0,
                       f"Le croupier a un blackjack : la mise de {bet_txt}{extra} est perdue.")
    if dealer.is_bust:
        return Outcome("gagne", "payer", bet,
                       f"Le croupier crève ({dealer.total}) : gain 1:1 = {bet_txt}.")
    if hand.total > dealer.total:
        return Outcome("gagne", "payer", bet,
                       f"{hand.total} contre {dealer.total} : gain 1:1 = {bet_txt}.")
    if hand.total < dealer.total:
        return Outcome("perd", "ramasser", 0,
                       f"{hand.total} contre {dealer.total} : la mise de {bet_txt} est perdue.")
    if rules.push_rule == "perdue":
        return Outcome("perd", "ramasser", 0,
                       f"Égalité à {hand.total} : selon la règle de la table, le croupier gagne.")
    return Outcome("egalite", "egalite", 0,
                   f"Égalité à {hand.total} : la mise de {bet_txt} reste au joueur.")


# ------------------------------------------------------------------ partie
@dataclass
class Seat:
    index: int                    # 0..4
    name: str
    hands: list[Hand] = field(default_factory=list)

    @property
    def bet(self) -> int:
        return self.hands[0].bet if self.hands else 0


@dataclass
class DealEvent:
    """Une carte qui part du sabot (pour l'animation)."""
    target: tuple                 # ('seat', seat_idx, hand_idx) ou ('dealer',)
    card: Card
    face_up: bool = True


class Round:
    """Un coup complet de blackjack, piloté étape par étape par l'interface.

    Phases : 'bets' → 'deal' → 'players' → 'dealer' → 'settle' → 'done'.
    """

    def __init__(self, rules: BlackjackRules, bets: list[int], shoe: Shoe | None = None,
                 level: int = 2, rng: random.Random | None = None):
        self.rules = rules
        self.rng = rng or random.Random()
        self.shoe = shoe or Shoe(rules.decks, self.rng)
        self.level = level
        lv = LEVELS.get(level, LEVELS[2])
        self.can_double = rules.allow_double and lv["double"]
        self.can_split = rules.allow_split and lv["split"]
        self.seats = [Seat(i, PLAYER_NAMES[i], [Hand(bet=b)]) for i, b in enumerate(bets)]
        self.dealer = Hand()
        self.hole_card: Card | None = None   # mode américain : carte cachée
        self.phase = "bets"
        self.turn: tuple[int, int] | None = None  # (seat, hand) en train de jouer

    # ------------------------------------------------------------ outils
    def _draw(self) -> Card:
        return self.shoe.draw()

    def hand_at(self, seat: int, hand: int) -> Hand:
        return self.seats[seat].hands[hand]

    def all_hands(self):
        for s in self.seats:
            for h_i, h in enumerate(s.hands):
                yield s.index, h_i, h

    # ------------------------------------------------------- distribution
    def initial_deal(self) -> list[DealEvent]:
        """Distribution initiale, dans l'ordre réglementaire."""
        events: list[DealEvent] = []
        for s in self.seats:
            c = self._draw()
            s.hands[0].cards.append(c)
            events.append(DealEvent(("seat", s.index, 0), c))
        c = self._draw()
        self.dealer.cards.append(c)
        events.append(DealEvent(("dealer",), c))
        for s in self.seats:
            c = self._draw()
            s.hands[0].cards.append(c)
            events.append(DealEvent(("seat", s.index, 0), c))
        if not self.rules.european:
            self.hole_card = self._draw()
            events.append(DealEvent(("dealer",), self.hole_card, face_up=False))
        self.phase = "deal"
        return events

    @property
    def up_card(self) -> Card:
        return self.dealer.cards[0]

    def dealer_peek_blackjack(self) -> bool:
        """Mode américain : le croupier vérifie s'il a un blackjack."""
        if self.rules.european or self.hole_card is None:
            return False
        if self.up_card.bj_value not in (10, 1):
            return False
        return hand_value([self.up_card, self.hole_card])[0] == 21

    # --------------------------------------------------- jeu des joueurs
    def start_players(self) -> None:
        self.phase = "players"
        self.turn = (0, 0)
        self._skip_finished()

    def _skip_finished(self) -> None:
        while self.turn is not None:
            s, h = self.turn
            hand = self.hand_at(s, h)
            if len(hand.cards) == 1:          # main issue d'une séparation
                return
            if not hand.finished:
                return
            self._next_hand()

    def _next_hand(self) -> None:
        s, h = self.turn
        if h + 1 < len(self.seats[s].hands):
            self.turn = (s, h + 1)
        elif s + 1 < len(self.seats):
            self.turn = (s + 1, 0)
        else:
            self.turn = None

    def current_hand(self) -> Hand | None:
        if self.turn is None:
            return None
        return self.hand_at(*self.turn)

    def player_decision(self) -> str:
        """Décision du joueur virtuel pour la main en cours."""
        hand = self.current_hand()
        if hand is None:
            return "none"
        if len(hand.cards) == 1:              # seconde carte après séparation
            return "card"
        seat = self.seats[self.turn[0]]
        can_split = self.can_split and len(seat.hands) == 1
        return basic_strategy(hand, self.up_card, self.can_double, can_split)

    def apply_decision(self, decision: str) -> list[DealEvent]:
        """Exécute la décision du joueur ; renvoie les cartes distribuées."""
        s, h = self.turn
        hand = self.hand_at(s, h)
        events: list[DealEvent] = []
        if decision == "stand":
            hand.stood = True
        elif decision in ("hit", "card"):
            c = self._draw()
            hand.cards.append(c)
            events.append(DealEvent(("seat", s, h), c))
            # As séparés : une seule carte, puis la main est terminée.
            if hand.from_split and hand.cards[0].rank == 1 and len(hand.cards) == 2:
                hand.stood = True
        elif decision == "double":
            hand.bet *= 2
            hand.doubled = True
            c = self._draw()
            hand.cards.append(c)
            events.append(DealEvent(("seat", s, h), c))
            hand.stood = True
        elif decision == "split":
            second = hand.cards.pop()
            hand.from_split = True
            new = Hand(cards=[second], bet=hand.bet, from_split=True)
            self.seats[s].hands.append(new)
            c = self._draw()
            hand.cards.append(c)
            events.append(DealEvent(("seat", s, h), c))
            if hand.cards[0].rank == 1:
                hand.stood = True
        else:
            raise ValueError(decision)
        if hand.finished:
            self._next_hand()
            self._skip_finished()
        return events

    # ------------------------------------------------------- croupier
    def start_dealer(self) -> list[DealEvent]:
        """Le croupier complète sa main (2e carte en européen, retourne en américain)."""
        self.phase = "dealer"
        self.turn = None
        if self.hole_card is not None:
            self.dealer.cards.append(self.hole_card)
            self.hole_card = None
            return []
        c = self._draw()
        self.dealer.cards.append(c)
        return [DealEvent(("dealer",), c)]

    def dealer_needs_to_play(self) -> bool:
        """Faux si aucune main n'attend le jeu du croupier (toutes crevées ou
        blackjack) : le croupier ne tire alors pas de carte supplémentaire."""
        return any(not h.is_bust and not h.is_blackjack for _, _, h in self.all_hands())

    def dealer_hit(self) -> DealEvent:
        c = self._draw()
        self.dealer.cards.append(c)
        return DealEvent(("dealer",), c)

    # --------------------------------------------------------- règlement
    def start_settlement(self) -> None:
        self.phase = "settle"

    def settlement_order(self) -> list[tuple[int, int]]:
        """Mains à régler, de la droite du croupier vers sa gauche (box 5 → 1)."""
        order = []
        for s in reversed(self.seats):
            for h_i in reversed(range(len(s.hands))):
                if not s.hands[h_i].collected:
                    order.append((s.index, h_i))
        return order

    def outcome(self, seat: int, hand: int) -> Outcome:
        return resolve(self.hand_at(seat, hand), self.dealer, self.rules)

    # ------------------------------------------------------- automatique
    def autoplay(self) -> None:
        """Joue tout le coup sans intervention (mode « situations »)."""
        self.initial_deal()
        self.start_players()
        while self.turn is not None:
            self.apply_decision(self.player_decision())
        self.start_dealer()
        if self.dealer_needs_to_play() and not self.dealer.is_blackjack:
            while dealer_should_hit(self.dealer, self.rules):
                self.dealer_hit()
        self.start_settlement()


# ---------------------------------------------------------------- générateurs
def random_bets(level: int, n_players: int, rules: BlackjackRules,
                rng: random.Random | None = None) -> list[int]:
    """Mises des joueurs virtuels, adaptées au niveau et au paiement du BJ."""
    rng = rng or random.Random()
    pool = list(LEVELS.get(level, LEVELS[2])["bets"])
    if rules.blackjack_payout == "6:5":
        pool = [b for b in pool if b % 500 == 0] or [500, 1000, 2500]
    return [rng.choice(pool) for _ in range(n_players)]


def situation_round(rules: BlackjackRules, level: int = 2, n_players: int = 4,
                    rng: random.Random | None = None, tries: int = 40) -> Round:
    """Coup déjà joué, prêt pour le règlement, avec au moins un gagnant."""
    rng = rng or random.Random()
    shoe = Shoe(rules.decks, rng)
    best = None
    for _ in range(tries):
        r = Round(rules, random_bets(level, n_players, rules, rng), shoe, level, rng)
        r.autoplay()
        winners = sum(1 for s, h, _ in r.all_hands() if r.outcome(s, h).action == "payer")
        if winners:
            return r
        best = r
        if shoe.needs_shuffle:
            shoe.shuffle()
    return best
