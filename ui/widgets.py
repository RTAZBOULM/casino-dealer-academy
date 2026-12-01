"""Widgets réutilisables : boutons, en-têtes, chronomètre, tableau des essais,
affichage animé d'une carte, table de jetons interactive, etc."""
from __future__ import annotations

import time

from PySide6.QtCore import (QEasingCurve, QPointF, QPropertyAnimation, QRectF, Qt, QTimer,
                            Signal, Property)
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen, QRadialGradient
from PySide6.QtWidgets import (QButtonGroup, QFrame, QGraphicsDropShadowEffect,
                               QGraphicsOpacityEffect, QGraphicsScene, QGraphicsView,
                               QHBoxLayout, QHeaderView, QLabel, QPushButton, QSizePolicy,
                               QTableWidget, QTableWidgetItem, QVBoxLayout, QWidget)

from config import CHIP_BY_VALUE, CHIP_VALUES, COLORS, format_euros
from modules.cards import Card

from .graphics import ChipItem, RackChipItem, move_anim, paint_card, paint_chip
from .theme import NUM_FONT, TITLE_FONT, font


# ------------------------------------------------------------------ boutons
def button(text: str, kind: str | None = None, shortcut: str | None = None,
           tooltip: str | None = None) -> QPushButton:
    b = QPushButton(text)
    if kind:
        b.setObjectName(kind)
    b.setCursor(Qt.PointingHandCursor)
    if shortcut:
        b.setShortcut(shortcut)
    if tooltip:
        b.setToolTip(tooltip)
    return b


def glow(widget: QWidget, color: str = COLORS["gold"], radius: int = 24) -> QGraphicsDropShadowEffect:
    eff = QGraphicsDropShadowEffect(widget)
    eff.setBlurRadius(radius)
    eff.setOffset(0, 0)
    eff.setColor(QColor(color))
    widget.setGraphicsEffect(eff)
    return eff


def label(text: str = "", name: str | None = None, wrap: bool = False,
          align=None) -> QLabel:
    lb = QLabel(text)
    if name:
        lb.setObjectName(name)
    lb.setWordWrap(wrap)
    if align is not None:
        lb.setAlignment(align)
    return lb


class Panel(QFrame):
    def __init__(self, gold: bool = False, parent=None):
        super().__init__(parent)
        self.setObjectName("PanelGold" if gold else "Panel")
        self.lay = QVBoxLayout(self)
        self.lay.setContentsMargins(18, 16, 18, 16)
        self.lay.setSpacing(10)


class Segmented(QWidget):
    """Groupe de boutons exclusifs (choix du niveau, du mode...)."""
    changed = Signal(object)

    def __init__(self, options: list[tuple[object, str]], current=None, parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        self.group = QButtonGroup(self)
        self.group.setExclusive(True)
        self.buttons = {}
        for key, text in options:
            b = QPushButton(text)
            b.setObjectName("Seg")
            b.setCheckable(True)
            b.setCursor(Qt.PointingHandCursor)
            self.group.addButton(b)
            self.buttons[key] = b
            lay.addWidget(b)
            b.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
        self.set_value(current if current is not None else options[0][0])

    def value(self):
        for k, b in self.buttons.items():
            if b.isChecked():
                return k
        return None

    def set_value(self, key) -> None:
        if key in self.buttons:
            self.buttons[key].setChecked(True)

    def setEnabled(self, on: bool) -> None:  # noqa: N802 - API Qt
        for b in self.buttons.values():
            b.setEnabled(on)


class ScreenHeader(QWidget):
    """Bandeau en haut de chaque écran : retour au menu, titre, zone libre à droite."""
    back = Signal()

    def __init__(self, title: str, subtitle: str = "", parent=None):
        super().__init__(parent)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 0, 4, 0)
        lay.setSpacing(14)
        self.back_btn = button("‹  Menu", "Ghost", tooltip="Retour au menu principal (Échap)")
        self.back_btn.setShortcut("Esc")
        self.back_btn.clicked.connect(self.back.emit)
        lay.addWidget(self.back_btn)
        col = QVBoxLayout()
        col.setSpacing(0)
        t = label(title.upper(), "Title")
        t.setStyleSheet("font-size: 18pt;")
        col.addWidget(t)
        if subtitle:
            col.addWidget(label(subtitle, "Subtitle"))
        lay.addLayout(col)
        lay.addStretch(1)
        self.right = QHBoxLayout()
        self.right.setSpacing(10)
        lay.addLayout(self.right)


# -------------------------------------------------------------- chronomètre
def fmt_time(seconds: float | None) -> str:
    if seconds is None:
        return "—"
    m, s = divmod(max(0.0, seconds), 60)
    return f"{int(m):02d}:{s:04.1f}".replace(".", ",")


class Chronometer(QLabel):
    """Chronomètre affiché (mm:ss,d)."""

    def __init__(self, parent=None):
        super().__init__("00:00,0", parent)
        self.setFont(font(NUM_FONT, 22, True))
        self.setStyleSheet(f"color: {COLORS['gold_light']}; padding: 2px 12px;"
                           f"border: 1px solid {COLORS['gold_dark']}; border-radius: 9px;"
                           "background: #0B0F0D;")
        self.setMinimumWidth(130)
        self.setAlignment(Qt.AlignCenter)
        self._start = None
        self._acc = 0.0
        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self._tick)

    def start(self) -> None:
        self._start = time.perf_counter()
        self.timer.start()

    def stop(self) -> float:
        if self._start is not None:
            self._acc += time.perf_counter() - self._start
            self._start = None
        self.timer.stop()
        self._tick()
        return self._acc

    def reset(self) -> None:
        self.timer.stop()
        self._start = None
        self._acc = 0.0
        self.setText("00:00,0")

    def elapsed(self) -> float:
        extra = time.perf_counter() - self._start if self._start is not None else 0.0
        return self._acc + extra

    @property
    def running(self) -> bool:
        return self._start is not None

    def _tick(self) -> None:
        self.setText(fmt_time(self.elapsed()))


# ------------------------------------------------------------ retour élève
class Feedback(QLabel):
    """Message de correction (vert = juste, rouge = erreur), avec fondu."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWordWrap(True)
        self.setAlignment(Qt.AlignCenter)
        self.setMinimumHeight(54)
        self.setFont(font(size=12))
        self.effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.effect)
        self.anim = QPropertyAnimation(self.effect, b"opacity", self)
        self.anim.setDuration(260)
        self.show_message("", "info")

    def show_message(self, text: str, kind: str = "info") -> None:
        colors = {"ok": (COLORS["ok"], "rgba(63,191,127,0.12)"),
                  "ko": (COLORS["ko"], "rgba(224,82,74,0.13)"),
                  "warn": (COLORS["orange"], "rgba(242,140,40,0.12)"),
                  "info": (COLORS["text_dim"], "transparent")}
        fg, bg = colors.get(kind, colors["info"])
        border = fg if kind != "info" else "transparent"
        self.setStyleSheet(f"color: {fg}; background: {bg}; border: 1px solid {border};"
                           "border-radius: 10px; padding: 8px 14px;")
        self.setText(text)
        self.anim.stop()
        self.anim.setStartValue(0.2)
        self.anim.setEndValue(1.0)
        self.anim.start()


# ------------------------------------------------------ tableau des essais
class PerfTable(QTableWidget):
    """Tableau « Essais / Temps / OK-KO » de 25 lignes, comme la fiche CCA."""

    def __init__(self, rows: int = 25, parent=None):
        super().__init__(rows, 3, parent)
        self.setHorizontalHeaderLabels(["Essai", "Temps", "OK/KO"])
        self.verticalHeader().setVisible(False)
        self.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.setEditTriggers(QTableWidget.NoEditTriggers)
        self.setSelectionMode(QTableWidget.NoSelection)
        self.setAlternatingRowColors(True)
        self.verticalHeader().setDefaultSectionSize(26)
        self.n_rows = rows

    def load(self, attempts: list[dict]) -> None:
        """`attempts` : du plus ancien au plus récent (on garde les 25 derniers)."""
        attempts = attempts[-self.n_rows:]
        for i in range(self.n_rows):
            num = QTableWidgetItem(f"{i + 1:02d}")
            num.setTextAlignment(Qt.AlignCenter)
            num.setFont(font(NUM_FONT, 10, True))
            self.setItem(i, 0, num)
            if i < len(attempts):
                a = attempts[i]
                t = QTableWidgetItem(fmt_time(a["duration"]))
                ok = QTableWidgetItem("OK" if a["success"] else "KO")
                ok.setForeground(QColor(COLORS["ok"] if a["success"] else COLORS["ko"]))
                ok.setFont(font(NUM_FONT, 10, True))
            else:
                t, ok = QTableWidgetItem(""), QTableWidgetItem("")
            for it in (t, ok):
                it.setTextAlignment(Qt.AlignCenter)
            self.setItem(i, 1, t)
            self.setItem(i, 2, ok)


# ------------------------------------------------------- carte à l'écran
class CardWidget(QWidget):
    """Grande carte affichée au centre des exercices, avec animation de retournement."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.card: Card | None = None
        self.face_up = False
        self._flip = 0.0
        self._slide = 0.0
        self.pile = 0          # cartes déjà passées (dessinées à gauche)
        self.remaining = 0     # cartes restantes (dessinées à droite)
        self.setMinimumSize(360, 300)
        self.anim = QPropertyAnimation(self, b"flip", self)
        self.anim.setDuration(260)
        self.anim.setEasingCurve(QEasingCurve.InOutQuad)

    def _get_flip(self):
        return self._flip

    def _set_flip(self, v):
        self._flip = v
        self.update()

    flip = Property(float, _get_flip, _set_flip)

    def show_card(self, card: Card | None, animate: bool = True) -> None:
        self.card = card
        if animate and card is not None:
            self.anim.stop()
            self.anim.setStartValue(0.0)
            self.anim.setEndValue(1.0)
            self.anim.start()
        else:
            self._flip = 1.0 if card is not None else 0.0
            self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        h = min(self.height() - 20, 300)
        w = h * 0.71
        cx, cy = self.width() / 2, self.height() / 2
        sw, sh = w * 0.6, w * 0.6 / 0.71
        # Paquet restant (dos) à droite
        for i in range(min(self.remaining, 10)):
            paint_card(p, QRectF(cx + w * 0.75 + i * 1.6, cy - sh / 2 - i * 1.6, sw, sh), None, False)
        # Cartes déjà passées à gauche
        for i in range(min(self.pile, 10)):
            paint_card(p, QRectF(cx - w * 0.75 - sw - i * 1.6, cy - sh / 2 - i * 1.6, sw, sh),
                       None, False)
        f = QFont(NUM_FONT)
        f.setPixelSize(14)
        p.setFont(f)
        p.setPen(QColor(COLORS["text_dim"]))
        if self.remaining:
            p.drawText(QRectF(cx + w * 0.75, cy + sh / 2 + 6, sw, 20), Qt.AlignCenter,
                       f"{self.remaining} restantes")
        if self.pile:
            p.drawText(QRectF(cx - w * 0.75 - sw, cy + sh / 2 + 6, sw, 20), Qt.AlignCenter,
                       f"{self.pile} passées")
        if self.card is None:
            r = QRectF(cx - w / 2, cy - h / 2, w, h)
            p.setPen(QPen(QColor(COLORS["gold_dark"]), 2, Qt.DashLine))
            p.setBrush(Qt.NoBrush)
            p.drawRoundedRect(r, 14, 14)
            return
        sx = abs(1 - 2 * self._flip) if self._flip < 1 else 1.0
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(0, 0, 0, 110))
        p.drawRoundedRect(QRectF(cx - w * sx / 2 + 6, cy - h / 2 + 10, w * sx, h), 14, 14)
        p.translate(cx, cy)
        p.scale(max(sx, 0.02), 1)
        paint_card(p, QRectF(-w / 2, -h / 2, w, h), self.card, face_up=self._flip >= 0.5)


# --------------------------------------------------- pile à décompter
class ChipPileWidget(QWidget):
    """Plusieurs piles de jetons mélangés (mode décomposition / examen)."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.values: list[int] = []
        self.setMinimumSize(420, 260)

    def set_values(self, values: list[int]) -> None:
        self.values = list(values)
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(4, 4, -4, -4)
        g = QRadialGradient(r.center(), r.width() * 0.7)
        g.setColorAt(0, QColor(COLORS["felt"]))
        g.setColorAt(1, QColor(COLORS["felt_dark"]))
        p.setPen(QPen(QColor(COLORS["gold_dark"]), 2))
        p.setBrush(g)
        p.drawRoundedRect(r, 18, 18)
        if not self.values:
            return
        # Une pile par valeur, vue de côté comme sur la table : on compte les
        # tranches, la face du jeton du dessus indique la valeur.
        groups: dict[int, int] = {}
        for v in self.values:
            groups[v] = groups.get(v, 0) + 1
        values = sorted(groups, reverse=True)
        rad = min(46.0, r.width() / (len(values) * 3.0))
        thick = rad * 0.42
        gap = rad * 2.7
        x0 = r.center().x() - (len(values) - 1) * gap / 2
        base_y = r.center().y() + max(groups.values()) * thick / 2 + rad * 0.3
        for i, v in enumerate(values):
            spec = CHIP_BY_VALUE[v]
            x = x0 + i * gap
            n = groups[v]
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(0, 0, 0, 90))
            p.drawEllipse(QPointF(x + rad * 0.1, base_y - thick * 0.2), rad * 1.05, rad * 0.36)
            for k in range(n):
                self._paint_slice(p, x, base_y - k * thick, rad, thick, spec)
            top = QPointF(x, base_y - n * thick)
            p.save()
            p.translate(top)
            p.scale(1.0, 0.38)
            paint_chip(p, QPointF(0, 0), rad, spec, shadow=False)
            p.restore()
            f = QFont(NUM_FONT)
            f.setPixelSize(int(rad * 0.5))
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(COLORS["gold_light"]))
            p.drawText(QRectF(x - rad * 1.3, top.y() - rad * 1.05, rad * 2.6, rad * 0.6),
                       Qt.AlignCenter, spec.label + " €")

    @staticmethod
    def _paint_slice(p: QPainter, x: float, bottom: float, rad: float, thick: float, spec) -> None:
        """Tranche d'un jeton vue de côté, avec les inserts de couleur."""
        base = QColor(spec.color)
        body = QRectF(x - rad, bottom - thick, 2 * rad, thick)
        g = QLinearGradient(body.topLeft(), body.topRight())
        g.setColorAt(0, base.darker(150))
        g.setColorAt(0.35, base.lighter(115))
        g.setColorAt(1, base.darker(160))
        p.setPen(QPen(base.darker(190), 1))
        p.setBrush(g)
        p.drawRoundedRect(body.adjusted(0, 0.5, 0, -0.5), thick * 0.35, thick * 0.35)
        p.setPen(Qt.NoPen)
        p.setBrush(QColor(spec.accent))
        for fx in (-0.72, -0.24, 0.24, 0.72):
            w = rad * 0.2 * (1 - abs(fx) * 0.45)
            p.drawRect(QRectF(x + fx * rad - w / 2, body.top() + thick * 0.22, w, thick * 0.56))


# --------------------------------------------------- table de paiement
class ChipTable(QGraphicsView):
    """Petit tapis avec une zone de paiement et le rack de 10 jetons.

    Clic (ou glisser) sur un jeton du rack : il est posé dans la zone.
    Clic sur un jeton posé : il retourne au rack. Signal `changed(total)`.
    """
    changed = Signal(int)

    W, H = 980.0, 430.0

    def __init__(self, sound=None, parent=None):
        super().__init__(parent)
        self.sound = sound
        self.setRenderHints(QPainter.Antialiasing | QPainter.TextAntialiasing |
                            QPainter.SmoothPixmapTransform)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setVerticalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.setFrameShape(QFrame.NoFrame)
        self.setStyleSheet("background: transparent;")
        self.scene_ = QGraphicsScene(0, 0, self.W, self.H, self)
        self.setScene(self.scene_)
        self.placed: list[ChipItem] = []
        self.enabled = True
        self.zone = QRectF(250, 30, 480, 210)
        self.rack: list[RackChipItem] = []
        xs = [65 + i * 94 for i in range(len(CHIP_VALUES))]
        for x, v in zip(xs, CHIP_VALUES):
            it = RackChipItem(v, 30, depth=4)
            it.setPos(x, 352)
            it.picked.connect(self.add_chip)
            it.dropped.connect(self._dropped)
            self.scene_.addItem(it)
            self.rack.append(it)
        self.setMinimumHeight(300)

    def drawBackground(self, p: QPainter, rect):
        r = QRectF(4, 4, self.W - 8, self.H - 8)
        g = QRadialGradient(QPointF(self.W / 2, self.H * 0.35), self.W * 0.65)
        g.setColorAt(0, QColor("#13734A"))
        g.setColorAt(1, QColor(COLORS["felt_dark"]))
        p.setPen(QPen(QColor(COLORS["gold_dark"]), 3))
        p.setBrush(g)
        p.drawRoundedRect(r, 26, 26)
        # Zone de paiement
        p.setPen(QPen(QColor(COLORS["felt_line"]), 2, Qt.DashLine))
        p.setBrush(QColor(0, 0, 0, 40))
        p.drawRoundedRect(self.zone, 20, 20)
        f = QFont(TITLE_FONT)
        f.setPixelSize(16)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 3)
        p.setFont(f)
        p.setPen(QColor(232, 210, 138, 150))
        p.drawText(QRectF(self.zone.left(), self.zone.bottom() - 30, self.zone.width(), 24),
                   Qt.AlignCenter, "ZONE DE PAIEMENT")
        # Rack
        rack = QRectF(18, 300, self.W - 36, 110)
        rg = QLinearGradient(rack.topLeft(), rack.bottomLeft())
        rg.setColorAt(0, QColor("#2B1D12"))
        rg.setColorAt(1, QColor("#120B06"))
        p.setPen(QPen(QColor(COLORS["gold_dark"]), 2))
        p.setBrush(rg)
        p.drawRoundedRect(rack, 14, 14)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.fitInView(QRectF(0, 0, self.W, self.H), Qt.KeepAspectRatio)

    def showEvent(self, e):
        super().showEvent(e)
        self.fitInView(QRectF(0, 0, self.W, self.H), Qt.KeepAspectRatio)

    # ----------------------------------------------------------- jetons
    def _relayout(self, animate: bool = True) -> None:
        groups: dict[int, list[ChipItem]] = {}
        for c in self.placed:
            groups.setdefault(c.value, []).append(c)
        values = sorted(groups, reverse=True)
        n = len(values)
        cols = max(1, n)
        step = min(70, (self.zone.width() - 40) / cols)
        x0 = self.zone.center().x() - step * (cols - 1) / 2
        for col, v in enumerate(values):
            for k, chip in enumerate(groups[v]):
                pos = QPointF(x0 + col * step, self.zone.top() + 130 - k * 7)
                chip.setZValue(10 + k)
                if animate:
                    anim = move_anim(chip, pos, 180)
                    anim.start()
                else:
                    chip.setPos(pos)

    def add_chip(self, value: int) -> None:
        if not self.enabled:
            return
        rack_item = next(r for r in self.rack if r.value == value)
        chip = ChipItem(value, 26, interactive=True)
        chip.setPos(rack_item.pos())
        chip.clicked.connect(self.remove_chip)
        self.scene_.addItem(chip)
        self.placed.append(chip)
        self._relayout()
        if self.sound:
            self.sound.play("chip")
        self.changed.emit(self.total())

    def _dropped(self, value: int, pos: QPointF) -> None:
        if self.zone.adjusted(-30, -30, 30, 30).contains(pos):
            self.add_chip(value)

    def remove_chip(self, chip: ChipItem) -> None:
        if not self.enabled or chip not in self.placed:
            return
        self.placed.remove(chip)
        self.scene_.removeItem(chip)
        self._relayout()
        self.changed.emit(self.total())

    def clear(self) -> None:
        for c in self.placed:
            self.scene_.removeItem(c)
        self.placed.clear()
        self.changed.emit(0)

    def set_chips(self, values: list[int]) -> None:
        """Pose directement une composition (affichage de la correction)."""
        self.clear()
        for v in values:
            chip = ChipItem(v, 26, interactive=True)
            chip.clicked.connect(self.remove_chip)
            self.scene_.addItem(chip)
            self.placed.append(chip)
        self._relayout(animate=False)
        self.changed.emit(self.total())

    def values(self) -> list[int]:
        return [c.value for c in self.placed]

    def total(self) -> int:
        return sum(self.values())

    def set_interactive(self, on: bool) -> None:
        self.enabled = on
        for r in self.rack:
            r.set_rack_enabled(on)


# --------------------------------------------------------- tuile du menu
class StatTile(QFrame):
    """Petit bloc chiffre + libellé (profil, bilans)."""

    def __init__(self, title: str, value: str = "—", parent=None):
        super().__init__(parent)
        self.setObjectName("Panel")
        lay = QVBoxLayout(self)
        lay.setContentsMargins(14, 10, 14, 10)
        lay.setSpacing(2)
        self.value_lbl = QLabel(value)
        self.value_lbl.setFont(font(NUM_FONT, 18, True))
        self.value_lbl.setStyleSheet(f"color: {COLORS['gold_light']};")
        t = QLabel(title.upper())
        t.setStyleSheet(f"color: {COLORS['text_dim']}; font-size: 8.5pt; letter-spacing: 1px;")
        lay.addWidget(self.value_lbl)
        lay.addWidget(t)

    def set_value(self, v: str) -> None:
        self.value_lbl.setText(v)


class ScoreBadge(QLabel):
    """Score « 7 / 10 » mis en forme."""

    def __init__(self, parent=None):
        super().__init__("0 / 0", parent)
        self.setFont(font(NUM_FONT, 16, True))
        self.setStyleSheet(f"color: {COLORS['text']}; padding: 4px 12px;"
                           f"border: 1px solid {COLORS['border']}; border-radius: 9px;"
                           "background: #0B0F0D;")
        self.setAlignment(Qt.AlignCenter)

    def set_score(self, ok: int, total: int) -> None:
        self.setText(f"✔ {ok}  /  {total}")
