"""Simulateur blackjack : l'apprenti tient la place du croupier.

La table est vue depuis la place du croupier (en bas) : les boxes des joueurs
sont disposées en arc face à lui, le sabot est à sa gauche, la défausse à sa
droite et son rack de jetons devant lui.

Déroulé d'un coup (chaque action est faite par l'apprenti et vérifiée) :
mises → distribution → annonce des mains → jeu des joueurs (cartes, doubles,
séparations, mains crevées à ramasser) → jeu du croupier (tirer / rester) →
règlement de droite à gauche (ramasser, payer avec le rack, égalité) → bilan.
"""
from __future__ import annotations

import math
import random

from PySide6.QtCore import (QEasingCurve, QParallelAnimationGroup, QPointF, QPropertyAnimation,
                            QRectF, Qt, QTimer, Signal)
from PySide6.QtGui import (QColor, QFont, QKeySequence, QLinearGradient, QPainter,
                           QPainterPath, QPen, QRadialGradient, QShortcut)
from PySide6.QtWidgets import (QFrame, QGraphicsScene, QGraphicsView, QGridLayout, QHBoxLayout,
                               QListWidget, QListWidgetItem, QVBoxLayout, QWidget)

from config import CHIP_VALUES, COLORS, PAYOUT_LABELS, format_euros
from modules import blackjack as bj
from modules import chip_training as ct
from modules.cards import Shoe

from .graphics import (CARD_H, CARD_W, AnimQueue, CardItem, ChipItem, LabelItem,
                       RackChipItem, move_anim, paint_card_back)
from .theme import NUM_FONT, TITLE_FONT
from .training_screen import AnswerEdit
from .widgets import (Chronometer, Feedback, Panel, ScoreBadge, ScreenHeader, Segmented,
                      button, fmt_time, label)

# ------------------------------------------------------------------ géométrie
W, H = 1600.0, 900.0
CENTER = QPointF(800, 830)          # place du croupier
RX, RY = 610.0, 530.0               # arc des boxes
BOX_ANGLES = [150, 120, 90, 60, 30]  # box 1 (première base) à gauche du croupier
SHOE_POS = QPointF(165, 712)
DISCARD_POS = QPointF(1435, 712)
DEALER_CARDS = QPointF(800, 702)
RACK_Y = 844.0
RACK_X0 = 800 - 4.5 * 64
VIEW_RECT = QRectF(28, 84, 1544, 816)   # partie utile de la scène
CARD_SCALE = 1.2
BOX_FOR_PLAYERS = {1: [2], 2: [1, 3], 3: [0, 2, 4], 4: [0, 1, 3, 4], 5: [0, 1, 2, 3, 4]}
DECISION_TEXT = {"hit": "« Carte ! »", "stand": "« Je reste. »", "double": "« Je double ! »",
                 "split": "« Je sépare ! »", "card": "« Carte sur la 2e main »"}
DECISION_BTN = {"hit": "Donner une carte", "card": "Donner une carte",
                "stand": "Main suivante", "double": "Doubler : mise + 1 carte",
                "split": "Séparer la paire"}


def _unit(p: QPointF) -> QPointF:
    n = math.hypot(p.x(), p.y()) or 1.0
    return QPointF(p.x() / n, p.y() / n)


def box_pos(b: int) -> QPointF:
    th = math.radians(BOX_ANGLES[b])
    return QPointF(CENTER.x() + RX * math.cos(th), CENTER.y() - RY * math.sin(th))


def box_dir(b: int) -> QPointF:
    """Vecteur unitaire de la box vers le croupier."""
    return _unit(CENTER - box_pos(b))


def box_tangent(b: int) -> QPointF:
    th = math.radians(BOX_ANGLES[b])
    return _unit(QPointF(RX * math.sin(th), RY * math.cos(th)))


def rack_pos(value: int) -> QPointF:
    return QPointF(RACK_X0 + CHIP_VALUES.index(value) * 64, RACK_Y)


# ===========================================================================
#  Scène : le tapis
# ===========================================================================
class TableScene(QGraphicsScene):
    def __init__(self, parent=None):
        super().__init__(0, 0, W, H, parent)
        self.rules = bj.BlackjackRules()
        self.occupied: dict[int, str] = {}   # box -> nom du joueur
        self.focus_box: int | None = None
        self.pay_spot: QPointF | None = None
        self.discard_n = 0                    # cartes dans la défausse
        self.bets: dict[int, str] = {}        # box -> mise totale affichée

    def drawBackground(self, p: QPainter, rect):
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(QRectF(0, 0, W, H), QColor("#0A0D0C"))
        # Bord rembourré
        rail = QPainterPath()
        rail.moveTo(CENTER.x() + 770, CENTER.y())
        rail.arcTo(QRectF(CENTER.x() - 770, CENTER.y() - 735, 1540, 1470), 0, 180)
        rail.closeSubpath()
        g = QLinearGradient(0, 90, 0, 840)
        g.setColorAt(0, QColor("#3A2416"))
        g.setColorAt(1, QColor("#1C110A"))
        p.setPen(QPen(QColor("#120B06"), 2))
        p.setBrush(g)
        p.drawPath(rail)
        # Tapis
        felt = QPainterPath()
        felt.moveTo(CENTER.x() + 735, CENTER.y())
        felt.arcTo(QRectF(CENTER.x() - 735, CENTER.y() - 700, 1470, 1400), 0, 180)
        felt.closeSubpath()
        fg = QRadialGradient(QPointF(800, 520), 820)
        fg.setColorAt(0, QColor("#147A4A"))
        fg.setColorAt(0.65, QColor(COLORS["felt"]))
        fg.setColorAt(1, QColor(COLORS["felt_dark"]))
        p.setPen(QPen(QColor(COLORS["gold_dark"]), 3))
        p.setBrush(fg)
        p.drawPath(felt)
        # Liseré doré intérieur
        p.setPen(QPen(QColor(232, 210, 138, 120), 2))
        p.setBrush(Qt.NoBrush)
        p.drawArc(QRectF(CENTER.x() - 700, CENTER.y() - 665, 1400, 1330), 0, 180 * 16)
        # Inscriptions en arc
        payout = PAYOUT_LABELS.get(self.rules.blackjack_payout, "3 CONTRE 2")
        self._arc_text(p, f"BLACKJACK PAIE {payout}", 300, 262, 19, QColor(COLORS["felt_line"]))
        s17 = ("LE CROUPIER TIRE À 16 ET RESTE À 17" if not self.rules.dealer_hits_soft17
               else "LE CROUPIER TIRE SUR 17 SOUPLE")
        self._arc_text(p, s17, 268, 232, 12, QColor(232, 210, 138, 190))
        if not self.rules.european:
            self._arc_text(p, "ASSURANCE PAIE 2 CONTRE 1", 400, 400, 13, QColor(232, 210, 138, 150))
        # Boxes
        for b in range(5):
            self._paint_box(p, b)
        # Sabot et défausse
        self._paint_shoe(p)
        self._paint_discard(p)
        # Rack du croupier
        rack = QRectF(RACK_X0 - 42, RACK_Y - 60, 9 * 64 + 84, 112)
        rg = QLinearGradient(rack.topLeft(), rack.bottomLeft())
        rg.setColorAt(0, QColor("#2D1E12"))
        rg.setColorAt(1, QColor("#0E0905"))
        p.setPen(QPen(QColor(COLORS["gold_dark"]), 2))
        p.setBrush(rg)
        p.drawRoundedRect(rack, 16, 16)
        for i in range(10):
            slot = QRectF(RACK_X0 + i * 64 - 29, RACK_Y - 52, 58, 96)
            p.setPen(QPen(QColor(0, 0, 0, 160), 1))
            p.setBrush(QColor(0, 0, 0, 70))
            p.drawRoundedRect(slot, 26, 26)
        # Zone de paiement active
        if self.pay_spot is not None:
            p.setPen(QPen(QColor(COLORS["orange"]), 3, Qt.DashLine))
            p.setBrush(QColor(242, 140, 40, 40))
            p.drawEllipse(self.pay_spot, 40, 40)

    def _arc_text(self, p: QPainter, text: str, rx: float, ry: float, size: int,
                  color: QColor) -> None:
        f = QFont(TITLE_FONT)
        f.setPixelSize(size)
        f.setBold(True)
        p.setFont(f)
        p.setPen(color)
        fm = p.fontMetrics()
        widths = [fm.horizontalAdvance(c) + size * 0.12 for c in text]
        total = sum(widths)
        # longueur d'arc approximative par degré au sommet de l'ellipse
        per_deg = math.radians(1) * rx
        span = total / per_deg
        angle = 90 + span / 2
        for c, w in zip(text, widths):
            a = angle - (w / 2) / per_deg
            th = math.radians(a)
            pt = QPointF(CENTER.x() + rx * math.cos(th), CENTER.y() - ry * math.sin(th))
            p.save()
            p.translate(pt)
            p.rotate(90 - a)
            p.drawText(QRectF(-w, -size, 2 * w, size * 1.4), Qt.AlignCenter, c)
            p.restore()
            angle -= w / per_deg

    def _paint_box(self, p: QPainter, b: int) -> None:
        pos = box_pos(b)
        occupied = b in self.occupied
        focus = self.focus_box == b
        p.setPen(QPen(QColor(COLORS["orange"] if focus else COLORS["felt_line"]),
                      4 if focus else 2))
        p.setBrush(QColor(0, 0, 0, 45 if occupied else 20))
        p.drawEllipse(pos, 44, 44)
        if focus:
            p.setPen(QPen(QColor(242, 140, 40, 90), 10))
            p.setBrush(Qt.NoBrush)
            p.drawEllipse(pos, 52, 52)
        f = QFont(NUM_FONT)
        f.setPixelSize(17)
        f.setBold(True)
        p.setFont(f)
        d = box_dir(b)
        name_pt = pos + QPointF(0, -66)
        p.setPen(QColor(232, 210, 138, 220 if occupied else 90))
        txt = f"BOX {b + 1}" + (f" · {self.occupied[b].upper()}" if occupied else "")
        if occupied and b in self.bets:
            txt += f" · {self.bets[b]}"
        p.drawText(QRectF(name_pt.x() - 120, name_pt.y() - 12, 240, 24), Qt.AlignCenter, txt)

    def _paint_shoe(self, p: QPainter) -> None:
        p.save()
        p.translate(SHOE_POS)
        p.rotate(-18)
        body = QRectF(-62, -78, 124, 150)
        g = QLinearGradient(body.topLeft(), body.bottomRight())
        g.setColorAt(0, QColor("#2C2C30"))
        g.setColorAt(1, QColor("#0D0D10"))
        p.setPen(QPen(QColor(COLORS["gold_dark"]), 2))
        p.setBrush(g)
        p.drawRoundedRect(body, 12, 12)
        paint_card_back(p, QRectF(-CARD_W / 2, -CARD_H / 2 + 6, CARD_W, CARD_H))
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 120))
        p.drawRect(QRectF(-62, 40, 124, 32))
        f = QFont(TITLE_FONT)
        f.setPixelSize(12)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 3)
        p.setFont(f)
        p.setPen(QColor(COLORS["gold_light"]))
        p.drawText(QRectF(-62, 44, 124, 24), Qt.AlignCenter, "SABOT")
        p.restore()

    def _paint_discard(self, p: QPainter) -> None:
        r = QRectF(DISCARD_POS.x() - 58, DISCARD_POS.y() - 72, 116, 144)
        p.setPen(QPen(QColor(232, 210, 138, 110), 2, Qt.DashLine))
        p.setBrush(QColor(0, 0, 0, 60))
        p.drawRoundedRect(r, 12, 12)
        f = QFont(TITLE_FONT)
        f.setPixelSize(12)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 3)
        p.setFont(f)
        p.setPen(QColor(232, 210, 138, 140))
        p.drawText(QRectF(r.left(), r.bottom() + 4, r.width(), 18), Qt.AlignCenter, "DÉFAUSSE")
        for i in range(min(self.discard_n, 40) // 2):
            paint_card_back(p, QRectF(DISCARD_POS.x() - CARD_W / 2,
                                      DISCARD_POS.y() - CARD_H / 2 - i * 0.6, CARD_W, CARD_H))


class TableView(QGraphicsView):
    def __init__(self, scene: QGraphicsScene, parent=None):
        super().__init__(scene, parent)
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing |
                            QPainter.SmoothPixmapTransform)
        self.setViewportUpdateMode(QGraphicsView.FullViewportUpdate)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.NoFrame)
        self.setStyleSheet("background: #0A0D0C; border-radius: 14px;")
        self.setMinimumSize(800, 450)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.fitInView(VIEW_RECT, Qt.KeepAspectRatio)

    def showEvent(self, e):
        super().showEvent(e)
        self.fitInView(VIEW_RECT, Qt.KeepAspectRatio)


# ===========================================================================
#  Écran et déroulé du coup
# ===========================================================================
class HandView:
    """Éléments graphiques d'une main de joueur."""

    def __init__(self):
        self.cards: list[CardItem] = []
        self.bet: list[ChipItem] = []
        self.pay: list[ChipItem] = []
        self.label: LabelItem | None = None


class BlackjackScreen(QWidget):
    back = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.rng = random.Random()
        self.shoe: Shoe | None = None
        self.shoe_decks = None
        self.round: bj.Round | None = None
        self.round_no = 0
        self.state = "idle"
        self.queue = AnimQueue(self)
        self.hands: dict[tuple[int, int], HandView] = {}
        self.dealer_cards: list[CardItem] = []
        self.dealer_label: LabelItem | None = None
        self.bubbles: dict[int, LabelItem] = {}
        self.discard_count = 0
        self.session_ok = 0
        self.session_err = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 4, 6, 4)
        root.setSpacing(10)
        header = ScreenHeader("Simulateur blackjack", "Vous êtes le croupier : distribuez, "
                              "annoncez, ramassez et payez")
        header.back.connect(self._go_back)
        self.mode_seg = Segmented([("partie", "Partie complète"), ("situations", "Situations de paiement")])
        self.level_seg = Segmented([(k, v["name"]) for k, v in bj.LEVELS.items()], 2)
        self.score = ScoreBadge()
        self.chrono = Chronometer()
        for w in (self.mode_seg, self.level_seg, self.score, self.chrono):
            header.right.addWidget(w)
        root.addWidget(header)

        body = QHBoxLayout()
        body.setSpacing(12)
        root.addLayout(body, 1)
        self.scene = TableScene(self)
        self.view = TableView(self.scene)
        body.addWidget(self.view, 1)

        side = Panel(gold=True)
        side.setFixedWidth(340)
        self.round_lbl = label("Aucun coup en cours", "Dim")
        side.lay.addWidget(self.round_lbl)
        self.instruction = label("Cliquez sur « Nouveau coup » pour ouvrir la table.",
                                 "Instruction", wrap=True)
        self.instruction.setMinimumHeight(74)
        side.lay.addWidget(self.instruction)
        row = QHBoxLayout()
        self.answer = AnswerEdit("Annonce")
        self.answer.setFixedWidth(170)
        self.answer.setMinimumHeight(50)
        self.answer.returnPressed.connect(self._submit_announcement)
        row.addWidget(self.answer)
        self.announce_btn = button("Annoncer ⏎", "Primary")
        self.announce_btn.setMinimumHeight(50)
        self.announce_btn.clicked.connect(self._submit_announcement)
        row.addWidget(self.announce_btn)
        side.lay.addLayout(row)
        self.main_btn = button("Nouveau coup", "Primary")
        self.main_btn.setMinimumHeight(50)
        self.main_btn.clicked.connect(self._main_action)
        side.lay.addWidget(self.main_btn)
        grid = QGridLayout()
        grid.setSpacing(8)
        self.hit_btn = button("Tirer", "Orange")
        self.stand_btn = button("Rester")
        self.hit_btn.clicked.connect(lambda: self._dealer_choice(True))
        self.stand_btn.clicked.connect(lambda: self._dealer_choice(False))
        grid.addWidget(self.hit_btn, 0, 0)
        grid.addWidget(self.stand_btn, 0, 1)
        self.pay_btn = button("Payer", "Primary")
        self.collect_btn = button("Ramasser", "Danger")
        self.push_btn = button("Égalité")
        self.pay_btn.clicked.connect(lambda: self._settle_choice("payer"))
        self.collect_btn.clicked.connect(lambda: self._settle_choice("ramasser"))
        self.push_btn.clicked.connect(lambda: self._settle_choice("egalite"))
        grid.addWidget(self.pay_btn, 1, 0)
        grid.addWidget(self.collect_btn, 1, 1)
        grid.addWidget(self.push_btn, 2, 0, 1, 2)
        self.validate_pay_btn = button("Valider le paiement ⏎", "Primary")
        self.validate_pay_btn.setMinimumHeight(46)
        self.clear_pay_btn = button("Reprendre les jetons", "Ghost")
        self.validate_pay_btn.clicked.connect(self._validate_payment)
        self.clear_pay_btn.clicked.connect(self._clear_payment)
        grid.addWidget(self.validate_pay_btn, 3, 0, 1, 2)
        grid.addWidget(self.clear_pay_btn, 4, 0, 1, 2)
        side.lay.addLayout(grid)
        self.feedback = Feedback()
        side.lay.addWidget(self.feedback)
        side.lay.addWidget(label("JOURNAL DU COUP", "Dim"))
        self.journal = QListWidget()
        self.journal.setWordWrap(True)
        side.lay.addWidget(self.journal, 1)
        body.addWidget(side)

        self.space = QShortcut(QKeySequence(Qt.Key_Space), self)
        self.space.activated.connect(self._space)
        self.enter = QShortcut(QKeySequence(Qt.Key_Return), self)
        self.enter.activated.connect(self._validate_payment)

        # Rack de jetons
        self.rack_items: list[RackChipItem] = []
        for v in CHIP_VALUES:
            it = RackChipItem(v, 26, depth=6)
            it.setPos(rack_pos(v) + QPointF(0, 18))
            it.setZValue(5)
            it.picked.connect(self._rack_pick)
            it.dropped.connect(self._rack_drop)
            self.scene.addItem(it)
            self.rack_items.append(it)
        self._set_rack(False)
        ctx.rules_changed.connect(self._rules_changed)
        self._rules_changed()
        self._set_controls()

    # =================================================================
    #  Outils d'interface
    # =================================================================
    def ms(self, base: int) -> int:
        return max(40, int(base * self.ctx.speed()))

    def _rules_changed(self) -> None:
        self.scene.rules = self.ctx.rules()
        self.scene.update()

    def _set_rack(self, on: bool) -> None:
        for r in self.rack_items:
            r.set_rack_enabled(on)

    def _set_controls(self, main: str | None = None, announce: bool = False,
                      dealer: bool = False, settle: bool = False, pay: bool = False) -> None:
        self.main_btn.setVisible(main is not None)
        if main:
            self.main_btn.setText(main + "   ␣")
        self.answer.setVisible(announce)
        self.announce_btn.setVisible(announce)
        self.answer.setEnabled(announce)
        if announce:
            self.answer.clear()
            self.answer.setFocus()
        else:
            self.view.setFocus()
        for b in (self.hit_btn, self.stand_btn):
            b.setVisible(dealer)
        for b in (self.pay_btn, self.collect_btn, self.push_btn):
            b.setVisible(settle)
        for b in (self.validate_pay_btn, self.clear_pay_btn):
            b.setVisible(pay)
        self._set_rack(pay)

    def log(self, text: str, kind: str = "info") -> None:
        colors = {"ok": COLORS["ok"], "ko": COLORS["ko"], "warn": COLORS["orange"],
                  "info": COLORS["text_dim"], "gold": COLORS["gold_light"]}
        it = QListWidgetItem(text)
        it.setForeground(QColor(colors.get(kind, COLORS["text"])))
        self.journal.insertItem(0, it)

    def good(self, text: str) -> None:
        self.correct += 1
        self.session_ok += 1
        self.feedback.show_message("✔  " + text, "ok")
        self.log("✔ " + text, "ok")
        self._update_score()

    def bad(self, text: str) -> None:
        self.errors += 1
        self.session_err += 1
        self.ctx.sound.play("error")
        self.feedback.show_message("✘  " + text, "ko")
        self.log("✘ " + text, "ko")
        self._update_score()

    def _update_score(self) -> None:
        self.score.setText(f"✔ {self.correct}   ✘ {self.errors}")

    def _space(self) -> None:
        if self.main_btn.isVisibleTo(self) and self.main_btn.isEnabled() and not self.queue.running:
            self._main_action()

    def _refresh_bets(self) -> None:
        """Met à jour le montant misé affiché à côté du nom de chaque joueur."""
        self.scene.bets = {}
        if self.round is not None:
            for s in self.round.seats:
                self.scene.bets[self.box_of(s.index)] = format_euros(sum(h.bet for h in s.hands))
        self.scene.update()

    def help_on(self) -> bool:
        return bj.LEVELS[self.level]["help"]

    # ----------------------------------------------------- positions
    def box_of(self, seat: int) -> int:
        return self.boxes[seat]

    def hand_anchor(self, seat: int, hand: int) -> QPointF:
        b = self.box_of(seat)
        n = len(self.round.seats[seat].hands)
        off = (hand - (n - 1) / 2) * 150
        return box_pos(b) + box_dir(b) * 150 + box_tangent(b) * off

    def bet_anchor(self, seat: int, hand: int) -> QPointF:
        b = self.box_of(seat)
        n = len(self.round.seats[seat].hands)
        off = (hand - (n - 1) / 2) * 150 if n > 1 else 0
        return box_pos(b) + box_tangent(b) * off

    def pay_anchor(self, seat: int, hand: int) -> QPointF:
        """Zone où l'on pose le paiement : à côté de la mise (derrière si main séparée)."""
        b = self.box_of(seat)
        if len(self.round.seats[seat].hands) == 1:
            return self.bet_anchor(seat, hand) + box_tangent(b) * 72
        return self.bet_anchor(seat, hand) - box_dir(b) * 64

    def card_pos(self, seat: int, hand: int, idx: int) -> QPointF:
        return self.hand_anchor(seat, hand) + QPointF(idx * 24, idx * 5)

    def dealer_pos(self, idx: int) -> QPointF:
        return DEALER_CARDS + QPointF((idx - 1) * 56, 0)

    # =================================================================
    #  Actions principales
    # =================================================================
    def _main_action(self) -> None:
        if self.queue.running:
            return
        handler = {
            "idle": self.new_round,
            "deal": self.do_deal,
            "player_action": self.do_player_action,
            "collect_bust": self.do_collect_bust,
            "done": self.new_round,
        }.get(self.state)
        if handler:
            handler()

    # ------------------------------------------------------- nouveau coup
    def new_round(self) -> None:
        self.state = "busy"
        self._set_controls()
        if self.round is not None:
            self._clear_table(then=self._start_round)
        else:
            self._start_round()

    def _start_round(self) -> None:
        self.journal.clear()
        self.feedback.show_message("", "info")
        self.level = self.level_seg.value()
        self.mode = self.mode_seg.value()
        rules = self.ctx.rules()
        self.scene.rules = rules
        lv = bj.LEVELS[self.level]
        n_players = lv["players"] if self.level != 2 else int(self.ctx.settings.get("bj_players", 4))
        n_players = max(1, min(5, n_players))
        self.correct = self.errors = 0
        self.pay_attempts = 0
        self._update_score()
        self.round_no += 1
        self.round_lbl.setText(f"Coup n° {self.round_no}  ·  {lv['name']}  ·  "
                               f"{'Partie' if self.mode == 'partie' else 'Situations'}")
        if self.mode == "situations":
            self.round = bj.situation_round(rules, self.level, n_players, self.rng)
        else:
            if self.shoe is None or self.shoe.needs_shuffle or self.shoe_decks != rules.decks:
                self.shoe = Shoe(rules.decks, self.rng)
                self.shoe_decks = rules.decks
                self.log(f"Carte de coupe : mélange d'un sabot de {rules.decks} jeux.", "gold")
                self.discard_count = 0
                self.scene.discard_n = 0
            self.round = bj.Round(rules, bj.random_bets(self.level, n_players, rules, self.rng),
                                  self.shoe, self.level, self.rng)
        self.boxes = BOX_FOR_PLAYERS[len(self.round.seats)]
        self.scene.occupied = {self.boxes[s.index]: s.name for s in self.round.seats}
        self.scene.update()
        self.hands = {(s.index, 0): HandView() for s in self.round.seats}
        self.dealer_cards = []
        self.chrono.reset()
        self.chrono.start()
        self.mode_seg.setEnabled(False)
        self.level_seg.setEnabled(False)
        # Mises posées par les joueurs
        group = QParallelAnimationGroup(self)
        for s in self.round.seats:
            first = s.hands[0]
            initial = first.bet // 2 if first.doubled else first.bet
            items = self._make_stack(initial, self.bet_anchor(s.index, 0))
            self.hands[(s.index, 0)].bet = items
            for it in items:
                target = it.pos()
                it.setPos(target - box_dir(self.box_of(s.index)) * 160)
                group.addAnimation(move_anim(it, target, self.ms(420)))
        self._refresh_bets()
        bets = ", ".join(f"{s.name} {format_euros(s.hands[0].bet // (2 if s.hands[0].doubled else 1))}"
                         for s in self.round.seats)
        self.log(f"Mises : {bets}", "info")
        self.ctx.sound.play("chip")
        if self.mode == "situations":
            self.queue.add(lambda: group)
            self.queue.add(self._place_situation)
            self.queue.start()
            return
        self.queue.add(lambda: group)
        self.queue.start()
        self.state = "deal"
        self.instruction.setText("Les jeux sont faits. Distribuez les cartes : une à chaque "
                                 "box de gauche à droite, une au croupier, puis la seconde.")
        self._set_controls(main="Distribuer")

    def _make_stack(self, amount: int, pos: QPointF, radius: float = 20.0) -> list[ChipItem]:
        comp = ct.optimal_composition(amount)
        values = [v for v, k in sorted(comp.items(), reverse=True) for _ in range(k)]
        items = []
        for i, v in enumerate(values):
            it = ChipItem(v, radius)
            it.setPos(pos + QPointF(0, -i * 5))
            it.setZValue(20 + i)
            self.scene.addItem(it)
            items.append(it)
        return items

    # ------------------------------------------------------- distribution
    def _card_anim(self, ev: bj.DealEvent, pos: QPointF, rotation: float = 0.0,
                   z: float = 30, store=None):
        """Crée une carte au sabot et l'anime jusqu'à sa place."""
        def step():
            item = CardItem(ev.card, face_up=False, scale=CARD_SCALE)
            item.setPos(SHOE_POS + QPointF(20, -30))
            item.setRotation(-18)
            item.setZValue(z)
            self.scene.addItem(item)
            if store is not None:
                store.append(item)
            self.ctx.sound.play("card")
            return move_anim(item, pos, self.ms(330), rotation=rotation,
                             flip_to=1.0 if ev.face_up else 0.0)
        return step

    def _queue_event(self, ev: bj.DealEvent) -> None:
        if ev.target[0] == "dealer":
            idx = len(self._pending_dealer)
            self._pending_dealer.append(ev)
            self.queue.add(self._card_anim(ev, self.dealer_pos(idx), 0, 30 + idx, self.dealer_cards))
        else:
            _, s, h = ev.target
            hv = self.hands[(s, h)]
            idx = self._pending_cards.setdefault((s, h), len(hv.cards))
            self._pending_cards[(s, h)] = idx + 1
            hand = self.round.hand_at(s, h)
            rot = 90 if hand.doubled and idx == 2 else 0
            self.queue.add(self._card_anim(ev, self.card_pos(s, h, idx), rot, 30 + idx, hv.cards))

    def do_deal(self) -> None:
        self.state = "busy"
        self._pending_dealer = []
        self._pending_cards = {}
        for ev in self.round.initial_deal():
            self._queue_event(ev)
        self._set_controls()
        self.instruction.setText("Distribution en cours…")
        self.queue.finished.connect(self._after_deal, Qt.SingleShotConnection)
        self.queue.start()

    def _after_deal(self) -> None:
        self.good("Distribution effectuée dans l'ordre réglementaire.")
        if self.round.dealer_peek_blackjack():
            self.log("Le croupier vérifie sa carte cachée : blackjack !", "gold")
            self._reveal_hole(self._go_settlement)
            return
        self.announce_list = [(s, h) for s, h, _ in self.round.all_hands()]
        self._next_announcement()

    # --------------------------------------------------------- annonces
    def _focus(self, seat: int | None, hand: int = 0) -> None:
        for (s, h), hv in self.hands.items():
            for c in hv.cards:
                c.highlight = seat is not None and s == seat and h == hand
                c.update()
        self.scene.focus_box = self.box_of(seat) if seat is not None else None
        self.scene.update()

    def _next_announcement(self) -> None:
        if not self.announce_list:
            self._focus(None)
            self._start_players()
            return
        s, h = self.announce_list[0]
        seat = self.round.seats[s]
        self._focus(s, h)
        self.state = "announce"
        self.instruction.setText(f"Annoncez la main de {seat.name} (box {self.box_of(s) + 1}).")
        self._announce_target = ("seat", s, h)
        self._after_announce = self._announced_initial
        self._set_controls(announce=True)

    def _announced_initial(self) -> None:
        self.announce_list.pop(0)
        self._next_announcement()

    def _submit_announcement(self) -> None:
        if not self.answer.isVisibleTo(self) or self.queue.running:
            return
        text = self.answer.text().strip()
        if not text:
            return
        if self._announce_target[0] == "dealer":
            hand, who = self.round.dealer, "Croupier"
        else:
            _, s, h = self._announce_target
            hand, who = self.round.hand_at(s, h), self.round.seats[s].name
        if bj.announcement_ok(text, hand):
            self.good(f"{who} : {hand.label()}.")
        else:
            hint = ""
            if hand.is_soft and hand.total < 21 and not hand.is_blackjack:
                hint = " (l'As compte 1 ou 11)"
            self.bad(f"{who} : vous avez annoncé « {text} », la main vaut {hand.label()}{hint}.")
        self._show_label(self._announce_target, hand)
        self.state = "busy"
        self._set_controls()
        QTimer.singleShot(self.ms(350), self._after_announce)

    def _show_label(self, target, hand: bj.Hand) -> None:
        if hand.is_blackjack:
            color, text = "#B8860B", "Blackjack"
        elif hand.is_bust:
            color, text = "#8E1B22", f"Crevé {hand.total}"
        else:
            color, text = "#0B0F0D", hand.label()
        if target[0] == "dealer":
            if self.dealer_label is None:
                self.dealer_label = LabelItem(text, color, size=21, border=COLORS["gold"])
                self.dealer_label.setZValue(80)
                self.scene.addItem(self.dealer_label)
            self.dealer_label.set_text(text, color)
            n = len(self.dealer_cards)
            self.dealer_label.setPos(self.dealer_pos(n - 1) + QPointF(92, 0))
            return
        _, s, h = target
        hv = self.hands[(s, h)]
        if hv.label is None:
            hv.label = LabelItem(text, color, size=18, border=COLORS["gold_dark"])
            hv.label.setZValue(80)
            self.scene.addItem(hv.label)
        hv.label.set_text(text, color)
        b = self.box_of(s)
        hv.label.setPos(self.hand_anchor(s, h) - box_tangent(b) * 74 + box_dir(b) * 22)

    # ------------------------------------------------------ jeu des joueurs
    def _start_players(self) -> None:
        self.round.start_players()
        self._next_player()

    def _bubble(self, seat: int, text: str | None) -> None:
        b = self.box_of(seat)
        if seat not in self.bubbles:
            lb = LabelItem("", "#F4F1E8", "#1B1406", size=17, border=COLORS["gold"])
            lb.setZValue(90)
            self.scene.addItem(lb)
            self.bubbles[seat] = lb
        lb = self.bubbles[seat]
        lb.set_text(text or "")
        lb.setPos(box_pos(b) + QPointF(0, -100))

    def _next_player(self) -> None:
        for s in list(self.bubbles):
            self._bubble(s, None)
        hand = self.round.current_hand()
        if hand is None:
            self._focus(None)
            self._dealer_phase()
            return
        s, h = self.round.turn
        self.decision = self.round.player_decision()
        seat = self.round.seats[s]
        self._focus(s, h)
        self._bubble(s, DECISION_TEXT[self.decision])
        part = f" (main {h + 1})" if len(seat.hands) > 1 else ""
        self.instruction.setText(f"{seat.name}{part}, {hand.label()} contre "
                                 f"{self.round.up_card.label} : {DECISION_TEXT[self.decision]}")
        self.state = "player_action"
        self._set_controls(main=DECISION_BTN[self.decision])

    def do_player_action(self) -> None:
        s, h = self.round.turn
        decision = self.decision
        hand = self.round.hand_at(s, h)
        self.state = "busy"
        self._set_controls()
        self._pending_dealer = []
        self._pending_cards = {}
        if decision == "stand":
            self.log(f"{self.round.seats[s].name} reste à {hand.total}.", "info")
            self.round.apply_decision("stand")
            self._next_player()
            return
        if decision == "double":
            extra = self._make_stack(hand.bet, self.bet_anchor(s, h) + box_tangent(self.box_of(s)) * 34)
            self.hands[(s, h)].bet.extend(extra)
            self.ctx.sound.play("chip")
            self.log(f"{self.round.seats[s].name} double : mise portée à "
                     f"{format_euros(hand.bet * 2)}.", "info")
        if decision == "split":
            self._do_split(s, h)
            return
        events = self.round.apply_decision(decision)
        self._refresh_bets()
        for ev in events:
            self._queue_event(ev)
        self.queue.finished.connect(lambda: self._announce_after_card(s, h),
                                    Qt.SingleShotConnection)
        self.queue.start()

    def _do_split(self, s: int, h: int) -> None:
        seat = self.round.seats[s]
        hv = self.hands[(s, h)]
        bet = self.round.hand_at(s, h).bet
        events = self.round.apply_decision("split")
        self._refresh_bets()
        self.log(f"{seat.name} sépare sa paire : deux mains de {format_euros(bet)}.", "info")
        new_hv = HandView()
        new_hv.cards.append(hv.cards.pop())
        self.hands[(s, len(seat.hands) - 1)] = new_hv
        new_hv.bet = self._make_stack(bet, self.bet_anchor(s, 1))
        group = QParallelAnimationGroup(self)
        for hand_idx, view in ((h, hv), (len(seat.hands) - 1, new_hv)):
            for i, c in enumerate(view.cards):
                group.addAnimation(move_anim(c, self.card_pos(s, hand_idx, i), self.ms(260)))
            for i, chip in enumerate(view.bet):
                group.addAnimation(move_anim(chip, self.bet_anchor(s, hand_idx) + QPointF(0, -i * 5),
                                             self.ms(260)))
        if hv.label:
            hv.label.set_text("")
        self.queue.add(lambda: group)
        for ev in events:
            self._queue_event(ev)
        self.queue.finished.connect(lambda: self._announce_after_card(s, h),
                                    Qt.SingleShotConnection)
        self.queue.start()

    def _announce_after_card(self, s: int, h: int) -> None:
        seat = self.round.seats[s]
        self._focus(s, h)
        self.state = "announce"
        self._announce_target = ("seat", s, h)
        self._after_announce = lambda: self._after_player_announce(s, h)
        part = f" (main {h + 1})" if len(seat.hands) > 1 else ""
        self.instruction.setText(f"Annoncez le nouveau total de {seat.name}{part}.")
        self._set_controls(announce=True)

    def _after_player_announce(self, s: int, h: int) -> None:
        hand = self.round.hand_at(s, h)
        if hand.is_bust:
            self.state = "collect_bust"
            self._bust_target = (s, h)
            self.instruction.setText(f"{self.round.seats[s].name} a crevé ({hand.total}). "
                                     "Ramassez immédiatement cartes et mise.")
            self._set_controls(main="Ramasser la main crevée")
        else:
            self._next_player()

    def do_collect_bust(self) -> None:
        self.state = "busy"
        s, h = self._bust_target
        hand = self.round.hand_at(s, h)
        hand.collected = True
        self._set_controls()
        self.good(f"Mise de {format_euros(hand.bet)} ramassée (main crevée).")
        self._collect_hand(s, h, then=self._next_player)

    # --------------------------------------------------------- croupier
    def _reveal_hole(self, then) -> None:
        events = self.round.start_dealer()
        hole = self.dealer_cards[-1] if len(self.dealer_cards) >= 2 else None
        if hole is not None:
            anim = QPropertyAnimation(hole, b"flip", self)
            anim.setDuration(self.ms(300))
            anim.setEndValue(1.0)
            self.queue.add(lambda: anim)
        self._pending_dealer = list(range(len(self.dealer_cards)))
        for ev in events:
            self._queue_event(ev)
        self.queue.finished.connect(then, Qt.SingleShotConnection)
        self.queue.start()

    def _dealer_phase(self) -> None:
        self.state = "dealer"
        self.instruction.setText("Au croupier : complétez votre main.")
        self.log("Tour du croupier.", "gold")
        self._reveal_hole(self._announce_dealer)

    def _announce_dealer(self) -> None:
        self.state = "announce"
        self._announce_target = ("dealer",)
        self._after_announce = self._dealer_after_announce
        self.instruction.setText("Annoncez le total du croupier.")
        self._set_controls(announce=True)

    def _dealer_after_announce(self) -> None:
        d = self.round.dealer
        if d.is_blackjack:
            self.log("Blackjack du croupier.", "gold")
            self._go_settlement()
        elif d.is_bust:
            self.log(f"Le croupier crève à {d.total} : toutes les mains en jeu sont payées.", "gold")
            self._go_settlement()
        elif not self.round.dealer_needs_to_play():
            self.log("Aucune main n'attend le croupier : il ne tire pas.", "info")
            self._go_settlement()
        else:
            self.state = "dealer_decide"
            soft = " (souple)" if d.is_soft else ""
            self.instruction.setText(f"Croupier : {d.total}{soft}. Tirer ou rester ?")
            self._set_controls(dealer=True)

    def _dealer_choice(self, hit: bool) -> None:
        if self.state != "dealer_decide" or self.queue.running:
            return
        d = self.round.dealer
        must = bj.dealer_should_hit(d, self.ctx.rules())
        rule = ("le croupier tire sur 17 souple" if self.ctx.rules().dealer_hits_soft17
                else "le croupier reste sur tous les 17")
        if hit == must:
            self.good(f"Le croupier {'tire' if must else 'reste'} à {d.total}.")
        else:
            why = (f"à {d.total}, le croupier doit tirer (il tire jusqu'à 16)" if must
                   else f"à {d.total}, le croupier doit rester ({rule})")
            self.bad(f"Erreur : {why}.")
        self.state = "busy"
        self._set_controls()
        if must:
            ev = self.round.dealer_hit()
            self._pending_dealer = list(range(len(self.dealer_cards)))
            self._queue_event(ev)
            self.queue.finished.connect(self._announce_dealer, Qt.SingleShotConnection)
            self.queue.start()
        else:
            self._go_settlement()

    # ---------------------------------------------------------- règlement
    def _go_settlement(self) -> None:
        self.round.start_settlement()
        if self.dealer_label is None or not self.dealer_label.text:
            self._show_label(("dealer",), self.round.dealer)
        self.settle_list = self.round.settlement_order()
        self.log("Règlement : de votre droite vers votre gauche.", "gold")
        self._next_settlement()

    def _next_settlement(self) -> None:
        self.scene.pay_spot = None
        if not self.settle_list:
            self._focus(None)
            self._finish_round()
            return
        s, h = self.settle_list[0]
        seat = self.round.seats[s]
        hand = self.round.hand_at(s, h)
        self._focus(s, h)
        part = f" (main {h + 1})" if len(seat.hands) > 1 else ""
        d = self.round.dealer
        dealer_txt = "Blackjack" if d.is_blackjack else (f"crevé ({d.total})" if d.is_bust else str(d.total))
        player_txt = "Blackjack" if hand.is_blackjack else (f"crevé ({hand.total})" if hand.is_bust
                                                            else str(hand.total))
        self.instruction.setText(f"{seat.name}{part} — mise {format_euros(hand.bet)} : "
                                 f"{player_txt} contre croupier {dealer_txt}. Votre décision ?")
        self.state = "settle"
        self._set_controls(settle=True)

    def _settle_choice(self, choice: str) -> None:
        if self.state != "settle" or self.queue.running:
            return
        s, h = self.settle_list[0]
        out = self.round.outcome(s, h)
        name = self.round.seats[s].name
        if choice == out.action:
            self.good(f"{name} : {bj.SETTLE_LABELS[choice]}. {out.explanation}")
        else:
            self.bad(f"{name} : il fallait « {bj.SETTLE_LABELS[out.action]} », pas "
                     f"« {bj.SETTLE_LABELS[choice]} ». {out.explanation}")
        self.state = "busy"
        self._set_controls()
        if out.action == "ramasser":
            self.round.hand_at(s, h).collected = True
            self._collect_hand(s, h, then=self._settled)
        elif out.action == "egalite":
            hv = self.hands[(s, h)]
            if hv.label:
                hv.label.set_text("Égalité", "#2B4A7A")
            QTimer.singleShot(self.ms(350), self._settled)
        else:
            self._start_payment(s, h, out, revealed=choice != out.action)

    def _settled(self) -> None:
        self.settle_list.pop(0)
        self._next_settlement()

    # ----------------------------------------------------------- paiement
    def _start_payment(self, s: int, h: int, out: bj.Outcome, revealed: bool) -> None:
        self.pay_target = (s, h)
        self.pay_outcome = out
        self.pay_attempts = 0
        self.state = "pay"
        self.scene.pay_spot = self.pay_anchor(s, h)
        self.scene.update()
        seat = self.round.seats[s]
        hint = f" Montant : {format_euros(out.gain)}." if (self.help_on() or revealed) else ""
        self.instruction.setText(f"Payez {seat.name} : composez le gain avec votre rack "
                                 f"(clic ou glisser vers la zone orange).{hint}")
        self._set_controls(pay=True)

    def _rack_pick(self, value: int) -> None:
        if self.state != "pay":
            return
        self._add_pay_chip(value, rack_pos(value))

    def _rack_drop(self, value: int, pos: QPointF) -> None:
        if self.state != "pay":
            return
        spot = self.pay_anchor(*self.pay_target)
        if math.hypot(pos.x() - spot.x(), pos.y() - spot.y()) < 110:
            self._add_pay_chip(value, pos)

    def _add_pay_chip(self, value: int, start: QPointF) -> None:
        s, h = self.pay_target
        hv = self.hands[(s, h)]
        chip = ChipItem(value, 20, interactive=True)
        chip.setPos(start)
        chip.setZValue(60 + len(hv.pay))
        chip.clicked.connect(self._remove_pay_chip)
        self.scene.addItem(chip)
        hv.pay.append(chip)
        self.ctx.sound.play("chip")
        self._relayout_pay(hv)

    def _relayout_pay(self, hv: HandView) -> None:
        s, h = self.pay_target
        spot = self.pay_anchor(s, h)
        ordered = sorted(hv.pay, key=lambda c: -c.value)
        for i, c in enumerate(ordered):
            c.setZValue(60 + i)
            move_anim(c, spot + QPointF(0, -i * 5), self.ms(160)).start()

    def _remove_pay_chip(self, chip: ChipItem) -> None:
        if self.state != "pay":
            return
        hv = self.hands[self.pay_target]
        if chip in hv.pay:
            hv.pay.remove(chip)
            self.scene.removeItem(chip)
            self._relayout_pay(hv)

    def _clear_payment(self) -> None:
        if self.state != "pay":
            return
        hv = self.hands[self.pay_target]
        for c in hv.pay:
            self.scene.removeItem(c)
        hv.pay.clear()

    def _validate_payment(self) -> None:
        if self.state != "pay" or self.queue.running:
            return
        s, h = self.pay_target
        hv = self.hands[(s, h)]
        out = self.pay_outcome
        chk = ct.check_payment(out.gain, [c.value for c in hv.pay])
        name = self.round.seats[s].name
        if chk.exact:
            if chk.adapted:
                self.good(f"Paiement de {name} : {chk.message}")
            else:
                self.correct += 1
                self.session_ok += 1
                self._update_score()
                self.feedback.show_message("⚠  " + chk.message, "warn")
                self.log("⚠ " + chk.message, "warn")
            self.ctx.sound.play("ok")
            self._finish_payment()
            return
        self.pay_attempts += 1
        self.bad(f"Paiement de {name} : {chk.message}")
        if self.pay_attempts >= 2:
            self.log("Correction : le paiement exact est posé pour vous.", "warn")
            self._clear_payment()
            for v, k in chk.optimal.items():
                for _ in range(k):
                    self._add_pay_chip(v, rack_pos(v))
            self._set_controls()
            QTimer.singleShot(self.ms(1400), self._finish_payment)
        else:
            self.instruction.setText(self.instruction.text().split(" Corrigez")[0] +
                                     " Corrigez votre paiement (cliquez un jeton posé pour le reprendre).")

    def _finish_payment(self) -> None:
        self.state = "paid"
        self._set_controls()
        s, h = self.pay_target
        hv = self.hands[(s, h)]
        for c in hv.pay:
            c.interactive = False
            c.setCursor(Qt.ArrowCursor)
        if hv.label:
            hv.label.set_text(f"Payé {format_euros(self.pay_outcome.gain)}", "#1F6B3A")
        self.scene.pay_spot = None
        self.scene.update()
        QTimer.singleShot(self.ms(300), self._settled)

    # ------------------------------------------------------ ramassage
    def _collect_hand(self, s: int, h: int, then) -> None:
        """Mise vers le rack du croupier, cartes vers la défausse."""
        hv = self.hands[(s, h)]
        group = QParallelAnimationGroup(self)
        for chip in hv.bet:
            group.addAnimation(move_anim(chip, rack_pos(chip.value), self.ms(420),
                                         curve=QEasingCurve.InOutCubic))
        for c in hv.cards:
            self.discard_count += 1
            c.setZValue(10 + self.discard_count * 0.01)
            group.addAnimation(move_anim(c, DISCARD_POS + QPointF(0, -min(self.discard_count, 40) * 0.6),
                                         self.ms(420), rotation=0, flip_to=0.0))
        if hv.label:
            hv.label.set_text("")
        self.ctx.sound.play("chip")

        def done():
            for chip in hv.bet:
                self.scene.removeItem(chip)
            hv.bet = []
            then()
        group.finished.connect(done)
        group.start()
        self._last_group = group

    # ------------------------------------------------------------ bilan
    def _finish_round(self) -> None:
        duration = self.chrono.stop()
        self.state = "done"
        lv = bj.LEVELS[self.level]
        late = lv["time"] and duration > lv["time"]
        success = self.errors == 0
        xp = self.ctx.record("blackjack", self.mode, self.level, duration, self.correct,
                             self.errors, success, self.correct,
                             lv["time"] or 60.0 * len(self.round.seats) / 2,
                             {"players": len(self.round.seats)})
        if success:
            self.ctx.sound.play("levelup")
        msg = (f"Coup terminé en {fmt_time(duration)} : {self.correct} action(s) juste(s), "
               f"{self.errors} erreur(s). +{xp} XP.")
        if late:
            msg += f" Temps limite dépassé ({lv['time']} s)."
        self.feedback.show_message(msg, "ok" if success else "warn")
        self.log(msg, "gold")
        self.instruction.setText("Coup terminé. Préparez le coup suivant.")
        self._set_controls(main="Coup suivant")
        self.mode_seg.setEnabled(True)
        self.level_seg.setEnabled(True)

    def _clear_table(self, then) -> None:
        """Fin du coup : cartes à la défausse, gains et mises rendus aux joueurs."""
        group = QParallelAnimationGroup(self)
        to_remove = []
        for (s, h), hv in self.hands.items():
            out_dir = -box_dir(self.box_of(s)) * 260
            for chip in hv.bet + hv.pay:
                group.addAnimation(move_anim(chip, chip.pos() + out_dir, self.ms(380)))
                to_remove.append(chip)
            for c in hv.cards:
                self.discard_count += 1
                group.addAnimation(move_anim(c, DISCARD_POS + QPointF(0, -min(self.discard_count, 40) * 0.6),
                                             self.ms(380), rotation=0, flip_to=0.0))
            if hv.label:
                to_remove.append(hv.label)
        for c in self.dealer_cards:
            self.discard_count += 1
            group.addAnimation(move_anim(c, DISCARD_POS + QPointF(0, -min(self.discard_count, 40) * 0.6),
                                         self.ms(380), rotation=0, flip_to=0.0))
        if self.dealer_label:
            to_remove.append(self.dealer_label)
            self.dealer_label = None
        for lb in self.bubbles.values():
            to_remove.append(lb)
        self.bubbles = {}

        def done():
            for it in to_remove:
                if it.scene() is self.scene:
                    self.scene.removeItem(it)
            # Les cartes rejoignent la pile dessinée de la défausse
            for item in list(self.scene.items()):
                if isinstance(item, CardItem):
                    self.scene.removeItem(item)
            self.scene.discard_n = self.discard_count
            self.scene.update()
            then()
        self.queue.add(lambda: group)
        self.queue.finished.connect(done, Qt.SingleShotConnection)
        self.queue.start()

    # ------------------------------------------------------- situations
    def _place_situation(self):
        """Pose instantanément un coup déjà joué, puis passe au règlement."""
        r = self.round
        group = QParallelAnimationGroup(self)
        for s in r.seats:
            for h in range(len(s.hands)):
                self.hands.setdefault((s.index, h), HandView())
        for (s, h), hv in self.hands.items():
            hand = r.hand_at(s, h)
            if h > 0 or not hv.bet:
                if not hv.bet:
                    hv.bet = self._make_stack(hand.bet if not hand.doubled else hand.bet // 2,
                                              self.bet_anchor(s, h))
            else:
                for i, chip in enumerate(hv.bet):
                    chip.setPos(self.bet_anchor(s, h) + QPointF(0, -i * 5))
            if hand.doubled:
                hv.bet.extend(self._make_stack(hand.bet // 2, self.bet_anchor(s, h) +
                                               box_tangent(self.box_of(s)) * 34))
            for i, card in enumerate(hand.cards):
                item = CardItem(card, face_up=False, scale=CARD_SCALE)
                item.setPos(SHOE_POS)
                item.setZValue(30 + i)
                self.scene.addItem(item)
                hv.cards.append(item)
                rot = 90 if hand.doubled and i == 2 else 0
                group.addAnimation(move_anim(item, self.card_pos(s, h, i), self.ms(450),
                                             rotation=rot, flip_to=1.0))
            self._show_label(("seat", s, h), hand)
        for i, card in enumerate(r.dealer.cards):
            item = CardItem(card, face_up=False, scale=CARD_SCALE)
            item.setPos(SHOE_POS)
            item.setZValue(30 + i)
            self.scene.addItem(item)
            self.dealer_cards.append(item)
            group.addAnimation(move_anim(item, self.dealer_pos(i), self.ms(450), flip_to=1.0))
        self.ctx.sound.play("card")
        self._show_label(("dealer",), r.dealer)
        group.finished.connect(self._go_settlement)
        self.instruction.setText("Le coup est joué : à vous de régler la table.")
        return group

    # ---------------------------------------------------------- navigation
    def _go_back(self) -> None:
        self.on_leave()
        self.back.emit()

    def on_leave(self) -> None:
        self.queue.clear()
        self.chrono.reset()
        for item in list(self.scene.items()):
            if not isinstance(item, RackChipItem):
                self.scene.removeItem(item)
        self.round = None
        self.hands = {}
        self.dealer_cards = []
        self.dealer_label = None
        self.bubbles = {}
        self.discard_count = 0
        self.scene.discard_n = 0
        self.scene.occupied = {}
        self.scene.bets = {}
        self.scene.focus_box = None
        self.scene.pay_spot = None
        self.scene.update()
        self.state = "idle"
        self.mode_seg.setEnabled(True)
        self.level_seg.setEnabled(True)
        self.instruction.setText("Cliquez sur « Nouveau coup » pour ouvrir la table.")
        self.round_lbl.setText("Aucun coup en cours")
        self.feedback.show_message("", "info")
        self._set_controls(main="Nouveau coup")

    def on_enter(self) -> None:
        self._rules_changed()
        if self.state == "idle":
            self._set_controls(main="Nouveau coup")

    # -------------------------------------------------- démonstration
    def demo(self, action: str) -> None:
        """Pour l'outil de capture : prépare un coup à un stade donné."""
        if action == "situations":
            self.mode_seg.set_value("situations")
            self.level_seg.set_value(3)
        self.new_round()
        if action == "deal":
            QTimer.singleShot(700, self.do_deal)
