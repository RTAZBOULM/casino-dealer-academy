"""Insigne de rang classé : plaque de casino hexagonale à la couleur du rang."""
from __future__ import annotations

import math

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen,
                           QRadialGradient)
from PySide6.QtWidgets import QWidget

from modules.ranked import RankInfo

from .graphics import draw_suit
from .theme import NUM_FONT

UNRANKED_COLOR = "#6E7873"

# Enseigne centrale selon le rang (Cuivre → Diamant, puis Champion)
TIER_SUITS = ["♣", "♣", "♦", "♦", "♥", "♥", "♠", "♠"]


def _hexagon(c: QPointF, r: float) -> QPainterPath:
    path = QPainterPath()
    for i in range(6):
        a = math.radians(60 * i - 90)
        pt = QPointF(c.x() + r * math.cos(a), c.y() + r * math.sin(a))
        path.moveTo(pt) if i == 0 else path.lineTo(pt)
    path.closeSubpath()
    return path


def _wings(p: QPainter, c: QPointF, r: float, color: QColor, count: int) -> None:
    """Lauriers de part et d'autre de la plaque (rangs Or et au-dessus)."""
    p.setPen(Qt.NoPen)
    p.setBrush(color)
    for side in (-1, 1):
        for i in range(count):
            a = math.radians(200 - i * 22) if side < 0 else math.radians(-20 + i * 22)
            x = c.x() + math.cos(a) * r * 1.02
            y = c.y() - math.sin(a) * r * 0.95 + r * 0.25
            p.save()
            p.translate(x, y)
            p.rotate(-math.degrees(a) + (90 if side < 0 else -90))
            leaf = QPainterPath()
            leaf.moveTo(0, -r * 0.16)
            leaf.quadTo(r * 0.09, 0, 0, r * 0.16)
            leaf.quadTo(-r * 0.09, 0, 0, -r * 0.16)
            p.drawPath(leaf)
            p.restore()


def _crown(p: QPainter, c: QPointF, w: float, color: QColor) -> None:
    path = QPainterPath()
    h = w * 0.55
    x0, y0 = c.x() - w / 2, c.y() + h / 2
    path.moveTo(x0, y0)
    path.lineTo(x0, y0 - h * 0.55)
    path.lineTo(x0 + w * 0.25, y0 - h * 0.2)
    path.lineTo(c.x(), y0 - h)
    path.lineTo(x0 + w * 0.75, y0 - h * 0.2)
    path.lineTo(x0 + w, y0 - h * 0.55)
    path.lineTo(x0 + w, y0)
    path.closeSubpath()
    p.setPen(QPen(color.darker(160), max(1.0, w * 0.04)))
    p.setBrush(color)
    p.drawPath(path)


def paint_rank_badge(p: QPainter, rect: QRectF, rank: RankInfo | None,
                     show_division: bool = True) -> None:
    """Dessine l'insigne dans `rect` (carré conseillé). `rank=None` : non classé."""
    p.save()
    p.setRenderHint(QPainter.Antialiasing)
    side = min(rect.width(), rect.height())
    c = rect.center()
    r = side * 0.40
    base = QColor(rank.color if rank else UNRANKED_COLOR)
    light, dark = base.lighter(150), base.darker(230)
    tier = rank.tier if rank else -1

    # Halo
    halo = QRadialGradient(c, r * 1.35)
    glow = QColor(base)
    glow.setAlpha(90 if tier >= 3 else 50)
    halo.setColorAt(0, glow)
    halo.setColorAt(1, QColor(0, 0, 0, 0))
    p.setPen(Qt.NoPen)
    p.setBrush(halo)
    p.drawEllipse(c, r * 1.35, r * 1.35)

    if tier >= 3:
        _wings(p, c, r, base.darker(120), 3 if tier < 6 else 4)

    # Plaque extérieure
    outer = _hexagon(c, r)
    g = QLinearGradient(QPointF(c.x(), c.y() - r), QPointF(c.x(), c.y() + r))
    g.setColorAt(0, light)
    g.setColorAt(0.5, base)
    g.setColorAt(1, dark)
    p.setPen(QPen(QColor(0, 0, 0, 160), max(1.0, side * 0.012)))
    p.setBrush(g)
    p.drawPath(outer)

    # Encoches du liseré (façon jeton)
    p.setBrush(QColor(255, 255, 255, 170))
    p.setPen(Qt.NoPen)
    for i in range(6):
        a = math.radians(60 * i - 60)
        pt = QPointF(c.x() + r * 0.87 * math.cos(a), c.y() + r * 0.87 * math.sin(a))
        p.save()
        p.translate(pt)
        p.rotate(60 * i + 30)
        p.drawRoundedRect(QRectF(-r * 0.13, -r * 0.035, r * 0.26, r * 0.07), 2, 2)
        p.restore()

    # Plaque intérieure
    inner = _hexagon(c, r * 0.72)
    gi = QLinearGradient(QPointF(c.x(), c.y() - r), QPointF(c.x(), c.y() + r))
    gi.setColorAt(0, QColor("#202A26"))
    gi.setColorAt(1, QColor("#0B0F0D"))
    p.setPen(QPen(light, max(1.0, side * 0.014)))
    p.setBrush(gi)
    p.drawPath(inner)

    # Enseigne centrale ou point d'interrogation
    if rank is None:
        f = QFont(NUM_FONT)
        f.setPixelSize(max(6, int(r * 0.75)))
        f.setBold(True)
        p.setFont(f)
        p.setPen(light)
        p.drawText(QRectF(c.x() - r, c.y() - r, 2 * r, 2 * r), Qt.AlignCenter, "?")
    else:
        if tier >= 7:
            _crown(p, QPointF(c.x(), c.y() - r * 0.16), r * 0.62, QColor("#F5D36B"))
            draw_suit(p, QPointF(c.x(), c.y() + r * 0.22), r * 0.32, "♠", light)
        else:
            dy = -r * 0.1 if show_division else 0
            draw_suit(p, QPointF(c.x(), c.y() + dy), r * 0.62, TIER_SUITS[tier], light)

    # Ruban avec la division
    if rank is not None and show_division and rank.division is not None:
        rw, rh = r * 0.95, r * 0.36
        rr = QRectF(c.x() - rw / 2, c.y() + r * 0.42, rw, rh)
        p.setPen(QPen(QColor(0, 0, 0, 180), max(1.0, side * 0.01)))
        gr = QLinearGradient(rr.topLeft(), rr.bottomLeft())
        gr.setColorAt(0, light)
        gr.setColorAt(1, base.darker(140))
        p.setBrush(gr)
        p.drawRoundedRect(rr, rh * 0.25, rh * 0.25)
        f = QFont(NUM_FONT)
        f.setPixelSize(max(6, int(rh * 0.78)))
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor("#111"))
        p.drawText(rr, Qt.AlignCenter, rank.roman)
    p.restore()


class RankBadge(QWidget):
    """Widget d'insigne de rang, taille fixe."""

    def __init__(self, size: int = 96, parent=None):
        super().__init__(parent)
        self.rank: RankInfo | None = None
        self.setFixedSize(size, size)

    def set_rank(self, rank: RankInfo | None) -> None:
        self.rank = rank
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        paint_rank_badge(p, QRectF(self.rect()), self.rank)


class RankLadder(QWidget):
    """Échelle des 8 rangs ; le rang actuel est mis en avant, les suivants sont grisés."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.current: int = -1          # indice du rang atteint (-1 : non classé)
        self.setMinimumHeight(118)

    def set_current(self, tier: int) -> None:
        self.current = tier
        self.update()

    def paintEvent(self, e):
        from modules.ranked import CHAMPION, CHAMPION_RP, TIER_RP, TIERS, rank_for
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        names = [n for n, _ in TIERS] + [CHAMPION[0]]
        n = len(names)
        cw = self.width() / n
        size = min(cw * 0.86, self.height() - 30)
        f = QFont(NUM_FONT)
        f.setPixelSize(12)
        for i, name in enumerate(names):
            cx = cw * i + cw / 2
            rect = QRectF(cx - size / 2, 2, size, size)
            rp = CHAMPION_RP if i == n - 1 else i * TIER_RP
            p.setOpacity(1.0 if i <= self.current else 0.32)
            if i == self.current:
                p.setPen(QPen(QColor("#F5D36B"), 2))
                p.setBrush(QColor(255, 215, 100, 28))
                p.drawRoundedRect(QRectF(cw * i + 3, 0, cw - 6, self.height()), 10, 10)
            paint_rank_badge(p, rect, rank_for(rp), show_division=False)
            f.setBold(i == self.current)
            p.setFont(f)
            p.setPen(QColor("#F3E7C4" if i == self.current else "#B9C2BD"))
            p.drawText(QRectF(cw * i, size + 6, cw, 20), Qt.AlignCenter, name)
        p.setOpacity(1.0)
