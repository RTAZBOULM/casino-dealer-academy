"""Dessin des cartes, des jetons et des éléments de table (tout est peint en code).

Contient :
- des fonctions de dessin réutilisables (`paint_card`, `paint_chip`, ...) ;
- des éléments de scène animables (`CardItem`, `ChipItem`, `RackChipItem`) ;
- `AnimQueue`, une file d'animations jouées l'une après l'autre.
"""
from __future__ import annotations

import math

from PySide6.QtCore import (QEasingCurve, QObject, QParallelAnimationGroup, QPointF,
                            QPropertyAnimation, QRectF, Qt, Signal, Property)
from PySide6.QtGui import (QBrush, QColor, QFont, QLinearGradient, QPainter, QPainterPath,
                           QPen, QRadialGradient)
from PySide6.QtWidgets import QGraphicsObject, QGraphicsItem

from config import CHIP_BY_VALUE, COLORS, ChipSpec
from modules.cards import Card

from .theme import NUM_FONT, TITLE_FONT

RED = QColor("#C0262D")
BLACK = QColor("#15171A")
CARD_W, CARD_H = 74.0, 104.0


# =========================================================================
#  Enseignes dessinées en vectoriel
# =========================================================================
def suit_path(suit: str) -> QPainterPath:
    """Enseigne dans un carré unité centré sur 0 (de -1 à 1)."""
    p = QPainterPath()
    if suit == "♦":
        p.moveTo(0, -1)
        p.lineTo(0.74, 0)
        p.lineTo(0, 1)
        p.lineTo(-0.74, 0)
        p.closeSubpath()
    elif suit == "♥":
        p.moveTo(0, 0.95)
        p.cubicTo(-0.55, 0.5, -1.0, 0.12, -1.0, -0.38)
        p.cubicTo(-1.0, -0.88, -0.42, -1.08, 0, -0.58)
        p.cubicTo(0.42, -1.08, 1.0, -0.88, 1.0, -0.38)
        p.cubicTo(1.0, 0.12, 0.55, 0.5, 0, 0.95)
    elif suit == "♠":
        p.moveTo(0, -1.0)
        p.cubicTo(0.55, -0.45, 1.0, -0.12, 1.0, 0.3)
        p.cubicTo(1.0, 0.72, 0.45, 0.85, 0.1, 0.5)
        p.cubicTo(0.14, 0.76, 0.26, 0.9, 0.46, 1.0)
        p.lineTo(-0.46, 1.0)
        p.cubicTo(-0.26, 0.9, -0.14, 0.76, -0.1, 0.5)
        p.cubicTo(-0.45, 0.85, -1.0, 0.72, -1.0, 0.3)
        p.cubicTo(-1.0, -0.12, -0.55, -0.45, 0, -1.0)
    else:  # ♣
        p.setFillRule(Qt.WindingFill)
        p.addEllipse(QPointF(0, -0.5), 0.44, 0.44)
        p.addEllipse(QPointF(-0.5, 0.12), 0.44, 0.44)
        p.addEllipse(QPointF(0.5, 0.12), 0.44, 0.44)
        p.moveTo(-0.1, 0.0)
        p.lineTo(0.1, 0.0)
        p.cubicTo(0.12, 0.6, 0.25, 0.88, 0.45, 1.0)
        p.lineTo(-0.45, 1.0)
        p.cubicTo(-0.25, 0.88, -0.12, 0.6, -0.1, 0.0)
        p.addRect(QRectF(-0.12, -0.1, 0.24, 0.5))
    return p


_SUIT_CACHE: dict[str, QPainterPath] = {}


def draw_suit(p: QPainter, center: QPointF, size: float, suit: str, color: QColor,
              flipped: bool = False) -> None:
    path = _SUIT_CACHE.setdefault(suit, suit_path(suit))
    p.save()
    p.translate(center)
    if flipped:
        p.rotate(180)
    p.scale(size / 2, size / 2)
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    p.drawPath(path)
    p.restore()


# =========================================================================
#  Cartes
# =========================================================================
PIP_LAYOUT = {
    2: [(0.5, 0.0), (0.5, 1.0)],
    3: [(0.5, 0.0), (0.5, 0.5), (0.5, 1.0)],
    4: [(0, 0), (1, 0), (0, 1), (1, 1)],
    5: [(0, 0), (1, 0), (0.5, 0.5), (0, 1), (1, 1)],
    6: [(0, 0), (1, 0), (0, 0.5), (1, 0.5), (0, 1), (1, 1)],
    7: [(0, 0), (1, 0), (0.5, 0.25), (0, 0.5), (1, 0.5), (0, 1), (1, 1)],
    8: [(0, 0), (1, 0), (0.5, 0.25), (0, 0.5), (1, 0.5), (0.5, 0.75), (0, 1), (1, 1)],
    9: [(0, 0), (1, 0), (0, 1 / 3), (1, 1 / 3), (0.5, 0.5), (0, 2 / 3), (1, 2 / 3), (0, 1), (1, 1)],
    10: [(0, 0), (1, 0), (0.5, 1 / 6), (0, 1 / 3), (1, 1 / 3), (0, 2 / 3), (1, 2 / 3),
         (0.5, 5 / 6), (0, 1), (1, 1)],
}


def paint_card_back(p: QPainter, r: QRectF) -> None:
    rad = r.width() * 0.08
    p.setPen(QPen(QColor("#E9E2D0"), max(1.0, r.width() * 0.02)))
    p.setBrush(QColor("#F5F0E4"))
    p.drawRoundedRect(r, rad, rad)
    inner = r.adjusted(r.width() * 0.07, r.width() * 0.07, -r.width() * 0.07, -r.width() * 0.07)
    g = QLinearGradient(inner.topLeft(), inner.bottomRight())
    g.setColorAt(0, QColor("#7A1020"))
    g.setColorAt(1, QColor("#3E0710"))
    p.setPen(Qt.NoPen)
    p.setBrush(g)
    p.drawRoundedRect(inner, rad * 0.6, rad * 0.6)
    # Treillis doré
    p.save()
    clip = QPainterPath()
    clip.addRoundedRect(inner, rad * 0.6, rad * 0.6)
    p.setClipPath(clip)
    pen = QPen(QColor(212, 175, 55, 110), max(0.6, r.width() * 0.012))
    p.setPen(pen)
    step = r.width() * 0.12
    x = inner.left() - inner.height()
    while x < inner.right() + inner.height():
        p.drawLine(QPointF(x, inner.top()), QPointF(x + inner.height(), inner.bottom()))
        p.drawLine(QPointF(x, inner.bottom()), QPointF(x + inner.height(), inner.top()))
        x += step
    p.restore()
    # Médaillon
    c = inner.center()
    rr = r.width() * 0.22
    p.setPen(QPen(QColor(COLORS["gold"]), max(1.0, r.width() * 0.02)))
    p.setBrush(QColor("#2A0509"))
    p.drawEllipse(c, rr, rr)
    f = QFont(TITLE_FONT)
    f.setPixelSize(max(6, int(r.width() * 0.16)))
    f.setBold(True)
    p.setFont(f)
    p.setPen(QColor(COLORS["gold_light"]))
    p.drawText(QRectF(c.x() - rr, c.y() - rr, 2 * rr, 2 * rr), Qt.AlignCenter, "CDA")


def _paint_index(p: QPainter, r: QRectF, card: Card, color: QColor) -> None:
    w, h = r.width(), r.height()
    f = QFont(TITLE_FONT)
    f.setPixelSize(max(6, int(h * 0.15)))
    f.setBold(True)
    p.setFont(f)
    p.setPen(color)
    box = QRectF(r.left() + w * 0.02, r.top() + h * 0.025, w * 0.24, h * 0.16)
    label = card.label
    if label == "10":
        f.setLetterSpacing(QFont.PercentageSpacing, 82)
        p.setFont(f)
    p.drawText(box, Qt.AlignCenter, label)
    draw_suit(p, QPointF(box.center().x(), box.bottom() + h * 0.065), h * 0.1, card.suit, color)


def paint_card_face(p: QPainter, r: QRectF, card: Card) -> None:
    w, h = r.width(), r.height()
    rad = w * 0.08
    g = QLinearGradient(r.topLeft(), r.bottomRight())
    g.setColorAt(0, QColor("#FFFFFF"))
    g.setColorAt(1, QColor("#F1ECE0"))
    p.setPen(QPen(QColor("#C9C2B3"), max(1.0, w * 0.012)))
    p.setBrush(g)
    p.drawRoundedRect(r, rad, rad)
    color = RED if card.is_red else BLACK
    # Indices dans deux coins opposés
    _paint_index(p, r, card, color)
    p.save()
    p.translate(r.center())
    p.rotate(180)
    p.translate(-r.center())
    _paint_index(p, r, card, color)
    p.restore()

    inner = QRectF(r.left() + w * 0.27, r.top() + h * 0.17, w * 0.46, h * 0.66)
    if card.rank == 1:
        draw_suit(p, inner.center(), h * 0.36, card.suit, color)
        return
    if card.is_face:
        _paint_face_card(p, inner.adjusted(-w * 0.03, -h * 0.03, w * 0.03, h * 0.03), card, color)
        return
    pip = h * (0.13 if card.rank < 9 else 0.115)
    area = inner.adjusted(pip * 0.3, pip * 0.45, -pip * 0.3, -pip * 0.45)
    for fx, fy in PIP_LAYOUT[card.rank]:
        pt = QPointF(area.left() + fx * area.width(), area.top() + fy * area.height())
        draw_suit(p, pt, pip, card.suit, color, flipped=fy > 0.5)


def _paint_face_card(p: QPainter, r: QRectF, card: Card, color: QColor) -> None:
    """Figure stylisée : cadre doré, lettre et enseigne (pas de portrait copié)."""
    w, h = r.width(), r.height()
    g = QLinearGradient(r.topLeft(), r.bottomLeft())
    g.setColorAt(0, QColor("#FBF3DC"))
    g.setColorAt(0.5, QColor("#F3E3B5"))
    g.setColorAt(1, QColor("#FBF3DC"))
    p.setPen(QPen(QColor(COLORS["gold_dark"]), max(1.0, w * 0.03)))
    p.setBrush(g)
    p.drawRect(r)
    p.setPen(QPen(color, max(0.8, w * 0.015)))
    p.setBrush(Qt.NoBrush)
    p.drawRect(r.adjusted(w * 0.07, w * 0.07, -w * 0.07, -w * 0.07))
    # Bandeau diagonal symétrique
    p.save()
    accent = QColor("#1F4E9A") if not card.is_red else QColor("#1F4E9A")
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(accent.red(), accent.green(), accent.blue(), 60))
    path = QPainterPath()
    path.moveTo(r.left() + w * 0.1, r.center().y() + h * 0.08)
    path.lineTo(r.right() - w * 0.1, r.center().y() - h * 0.08)
    path.lineTo(r.right() - w * 0.1, r.center().y() + h * 0.02)
    path.lineTo(r.left() + w * 0.1, r.center().y() + h * 0.18)
    path.closeSubpath()
    p.drawPath(path)
    p.restore()
    # Couronne simple pour le Roi et la Dame
    c = r.center()
    if card.rank in (12, 13):
        crown = QPainterPath()
        cw, ch = w * 0.42, h * 0.12
        top = r.top() + h * 0.16
        crown.moveTo(c.x() - cw / 2, top + ch)
        crown.lineTo(c.x() - cw / 2, top)
        crown.lineTo(c.x() - cw / 4, top + ch * 0.5)
        crown.lineTo(c.x(), top - ch * 0.15)
        crown.lineTo(c.x() + cw / 4, top + ch * 0.5)
        crown.lineTo(c.x() + cw / 2, top)
        crown.lineTo(c.x() + cw / 2, top + ch)
        crown.closeSubpath()
        p.setPen(QPen(QColor(COLORS["gold_dark"]), max(0.8, w * 0.02)))
        p.setBrush(QColor(COLORS["gold"]))
        p.drawPath(crown)
    f = QFont(TITLE_FONT)
    f.setPixelSize(max(8, int(h * 0.36)))
    f.setBold(True)
    p.setFont(f)
    p.setPen(color)
    p.drawText(QRectF(r.left(), c.y() - h * 0.24, w, h * 0.44), Qt.AlignCenter, card.label)
    draw_suit(p, QPointF(c.x(), r.bottom() - h * 0.17), h * 0.16, card.suit, color)


def paint_card(p: QPainter, r: QRectF, card: Card | None, face_up: bool = True) -> None:
    if face_up and card is not None:
        paint_card_face(p, r, card)
    else:
        paint_card_back(p, r)


# =========================================================================
#  Jetons
# =========================================================================
def paint_chip(p: QPainter, center: QPointF, r: float, spec: ChipSpec,
               highlight: bool = False, shadow: bool = True) -> None:
    base = QColor(spec.color)
    if shadow:
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 95))
        p.drawEllipse(center + QPointF(r * 0.07, r * 0.12), r, r)
    g = QRadialGradient(center - QPointF(r * 0.35, r * 0.35), r * 1.6)
    g.setColorAt(0, base.lighter(135))
    g.setColorAt(1, base.darker(135))
    p.setPen(QPen(base.darker(170), max(0.8, r * 0.05)))
    p.setBrush(g)
    p.drawEllipse(center, r, r)
    # Inserts sur la tranche
    p.setPen(Qt.NoPen)
    p.setBrush(QColor(spec.accent))
    for i in range(8):
        p.save()
        p.translate(center)
        p.rotate(i * 45 + 22.5)
        p.drawRoundedRect(QRectF(-r * 0.13, -r * 0.97, r * 0.26, r * 0.25), r * 0.05, r * 0.05)
        p.restore()
    # Anneau intérieur pointillé
    pen = QPen(QColor(spec.accent), max(0.6, r * 0.05))
    pen.setStyle(Qt.DashLine)
    p.setPen(pen)
    p.setBrush(Qt.NoBrush)
    p.drawEllipse(center, r * 0.69, r * 0.69)
    # Disque central
    ig = QRadialGradient(center - QPointF(r * 0.2, r * 0.2), r * 0.8)
    ig.setColorAt(0, base.lighter(125))
    ig.setColorAt(1, base)
    p.setPen(QPen(base.darker(150), max(0.6, r * 0.03)))
    p.setBrush(ig)
    p.drawEllipse(center, r * 0.56, r * 0.56)
    f = QFont(NUM_FONT)
    f.setBold(True)
    f.setPixelSize(max(6, int(r * (0.55 if len(spec.label) <= 2 else 0.4))))
    p.setFont(f)
    p.setPen(QColor(spec.text))
    p.drawText(QRectF(center.x() - r, center.y() - r, 2 * r, 2 * r), Qt.AlignCenter, spec.label)
    if highlight:
        p.setPen(QPen(QColor(COLORS["gold_light"]), max(1.5, r * 0.09)))
        p.setBrush(Qt.NoBrush)
        p.drawEllipse(center, r * 1.06, r * 1.06)


def paint_chip_stack(p: QPainter, base: QPointF, r: float, values: list[int],
                     dy: float | None = None) -> None:
    """Pile de jetons vue du dessus en légère perspective (le plus gros en bas)."""
    dy = r * 0.2 if dy is None else dy
    for i, v in enumerate(sorted(values, reverse=True)):
        paint_chip(p, QPointF(base.x(), base.y() - i * dy), r, CHIP_BY_VALUE[v], shadow=(i == 0))


# =========================================================================
#  Éléments de scène
# =========================================================================
class CardItem(QGraphicsObject):
    """Carte animable : position, rotation et retournement (propriété `flip`)."""

    def __init__(self, card: Card | None, face_up: bool = False, scale: float = 1.0):
        super().__init__()
        self.card = card
        self.w, self.h = CARD_W * scale, CARD_H * scale
        self._flip = 1.0 if face_up else 0.0
        self.setCacheMode(QGraphicsItem.DeviceCoordinateCache)
        self.highlight = False

    def boundingRect(self) -> QRectF:
        return QRectF(-self.w / 2 - 6, -self.h / 2 - 6, self.w + 14, self.h + 16)

    def paint(self, p: QPainter, option, widget=None) -> None:
        p.setRenderHint(QPainter.Antialiasing)
        sx = abs(math.cos(math.pi * self._flip))
        r = QRectF(-self.w / 2, -self.h / 2, self.w, self.h)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 80))
        p.drawRoundedRect(QRectF(r.left() * sx + 3, r.top() + 5, r.width() * sx, r.height()), 6, 6)
        p.save()
        p.scale(max(sx, 0.02), 1.0)
        paint_card(p, r, self.card, face_up=self._flip >= 0.5)
        p.restore()
        if self.highlight:
            p.setPen(QPen(QColor(COLORS["orange"]), 3))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r.adjusted(-3, -3, 3, 3), 8, 8)

    def _get_flip(self) -> float:
        return self._flip

    def _set_flip(self, v: float) -> None:
        self._flip = v
        self.update()

    flip = Property(float, _get_flip, _set_flip)


class ChipItem(QGraphicsObject):
    """Jeton posé sur la table ; un clic émet `clicked`."""
    clicked = Signal(object)

    def __init__(self, value: int, radius: float = 22.0, interactive: bool = False):
        super().__init__()
        self.value = value
        self.r = radius
        self.hover = False
        self.interactive = interactive
        if interactive:
            self.setAcceptHoverEvents(True)
            self.setCursor(Qt.PointingHandCursor)
            self.setToolTip("Clic : reprendre ce jeton")

    def boundingRect(self) -> QRectF:
        return QRectF(-self.r - 3, -self.r - 3, 2 * self.r + 8, 2 * self.r + 10)

    def paint(self, p: QPainter, option, widget=None) -> None:
        p.setRenderHint(QPainter.Antialiasing)
        paint_chip(p, QPointF(0, 0), self.r, CHIP_BY_VALUE[self.value], highlight=self.hover)

    def hoverEnterEvent(self, e):
        self.hover = True
        self.update()

    def hoverLeaveEvent(self, e):
        self.hover = False
        self.update()

    def mousePressEvent(self, e):
        if self.interactive:
            e.accept()
        else:
            super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        if self.interactive and self.contains(e.pos()):
            self.clicked.emit(self)


class RackChipItem(QGraphicsObject):
    """Colonne de jetons dans le rack du croupier.

    - un clic : émet `picked(value)` ;
    - un glisser-déposer : un jeton fantôme suit la souris puis émet
      `dropped(value, scene_pos)` au relâchement.
    """
    picked = Signal(int)
    dropped = Signal(int, QPointF)

    def __init__(self, value: int, radius: float = 26.0, depth: int = 5):
        super().__init__()
        self.value = value
        self.r = radius
        self.depth = depth
        self.enabled_rack = True
        self.hover = False
        self._press = None
        self._ghost: ChipItem | None = None
        self.setAcceptHoverEvents(True)
        self.setCursor(Qt.OpenHandCursor)
        self.setToolTip("Cliquez ou glissez ce jeton vers la zone de paiement")

    def boundingRect(self) -> QRectF:
        return QRectF(-self.r - 4, -self.r - 4 - self.depth * self.r * 0.16,
                      2 * self.r + 10, 2 * self.r + 12 + self.depth * self.r * 0.16)

    def paint(self, p: QPainter, option, widget=None) -> None:
        p.setRenderHint(QPainter.Antialiasing)
        if not self.enabled_rack:
            p.setOpacity(0.45)
        spec = CHIP_BY_VALUE[self.value]
        for i in range(self.depth):
            paint_chip(p, QPointF(0, -i * self.r * 0.16), self.r, spec,
                       highlight=self.hover and i == self.depth - 1 and self.enabled_rack,
                       shadow=i == 0)

    def set_rack_enabled(self, on: bool) -> None:
        self.enabled_rack = on
        self.setCursor(Qt.OpenHandCursor if on else Qt.ArrowCursor)
        self.update()

    def hoverEnterEvent(self, e):
        self.hover = True
        self.update()

    def hoverLeaveEvent(self, e):
        self.hover = False
        self.update()

    def mousePressEvent(self, e):
        if not self.enabled_rack or e.button() != Qt.LeftButton:
            e.ignore()
            return
        self._press = e.scenePos()
        e.accept()

    def mouseMoveEvent(self, e):
        if self._press is None:
            return
        if self._ghost is None and (e.scenePos() - self._press).manhattanLength() > 8:
            self._ghost = ChipItem(self.value, self.r)
            self._ghost.setZValue(1000)
            self._ghost.setOpacity(0.92)
            self.scene().addItem(self._ghost)
            self.setCursor(Qt.ClosedHandCursor)
        if self._ghost is not None:
            self._ghost.setPos(e.scenePos())

    def mouseReleaseEvent(self, e):
        if self._press is None:
            return
        self._press = None
        self.setCursor(Qt.OpenHandCursor)
        if self._ghost is not None:
            pos = self._ghost.pos()
            self.scene().removeItem(self._ghost)
            self._ghost = None
            self.dropped.emit(self.value, pos)
        else:
            self.picked.emit(self.value)


class LabelItem(QGraphicsObject):
    """Étiquette arrondie (valeur d'une main, bulle d'un joueur)."""

    def __init__(self, text: str = "", color: str = "#000000", fg: str = "#FFFFFF",
                 size: int = 15, border: str | None = None):
        super().__init__()
        self.text = text
        self.bg = QColor(color)
        self.fg = QColor(fg)
        self.border = QColor(border) if border else None
        self.font = QFont(NUM_FONT)
        self.font.setPixelSize(size)
        self.font.setBold(True)

    def set_text(self, text: str, color: str | None = None) -> None:
        self.prepareGeometryChange()
        self.text = text
        if color:
            self.bg = QColor(color)
        self.update()

    def _rect(self) -> QRectF:
        from PySide6.QtGui import QFontMetricsF
        fm = QFontMetricsF(self.font)
        w = fm.horizontalAdvance(self.text) + 22
        h = fm.height() + 8
        return QRectF(-w / 2, -h / 2, w, h)

    def boundingRect(self) -> QRectF:
        return self._rect().adjusted(-2, -2, 2, 2)

    def paint(self, p: QPainter, option, widget=None) -> None:
        if not self.text:
            return
        p.setRenderHint(QPainter.Antialiasing)
        r = self._rect()
        p.setPen(QPen(self.border, 1.5) if self.border else Qt.NoPen)
        p.setBrush(self.bg)
        p.drawRoundedRect(r, r.height() / 2, r.height() / 2)
        p.setFont(self.font)
        p.setPen(self.fg)
        p.drawText(r, Qt.AlignCenter, self.text)


# =========================================================================
#  File d'animations
# =========================================================================
class AnimQueue(QObject):
    """Joue des étapes l'une après l'autre.

    Chaque étape est une fonction qui renvoie une animation Qt (ou None pour
    une étape instantanée). `finished` est émis quand la file est vide.
    """
    finished = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.steps = []
        self.running = False
        self._current = None

    def add(self, step) -> None:
        self.steps.append(step)

    def start(self) -> None:
        if not self.running:
            self.running = True
            self._next()

    def _next(self) -> None:
        while self.steps:
            anim = self.steps.pop(0)()
            if anim is not None:
                self._current = anim
                anim.finished.connect(self._next)
                anim.start()
                return
        self.running = False
        self._current = None
        self.finished.emit()

    def clear(self) -> None:
        self.steps.clear()
        if self._current is not None:
            try:
                self._current.finished.disconnect(self._next)
            except (RuntimeError, TypeError):
                pass
            self._current.stop()
        self._current = None
        self.running = False


def move_anim(item: QGraphicsObject, to: QPointF, ms: int, rotation: float | None = None,
              flip_to: float | None = None, curve=QEasingCurve.OutCubic):
    """Animation de déplacement (+ rotation et retournement facultatifs)."""
    group = QParallelAnimationGroup(item)
    a = QPropertyAnimation(item, b"pos", group)
    a.setDuration(ms)
    a.setEndValue(to)
    a.setEasingCurve(curve)
    group.addAnimation(a)
    if rotation is not None:
        b = QPropertyAnimation(item, b"rotation", group)
        b.setDuration(ms)
        b.setEndValue(rotation)
        b.setEasingCurve(curve)
        group.addAnimation(b)
    if flip_to is not None:
        c = QPropertyAnimation(item, b"flip", group)
        c.setDuration(ms)
        c.setEndValue(flip_to)
        group.addAnimation(c)
    return group
