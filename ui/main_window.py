"""Fenêtre principale : navigation entre les écrans avec un fondu discret."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QRectF, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPen
from PySide6.QtWidgets import (QGraphicsOpacityEffect, QMainWindow, QStackedWidget,
                               QVBoxLayout, QWidget)

from config import APP_NAME, COLORS

from .context import AppContext
from .theme import TITLE_FONT


class PromotionOverlay(QWidget):
    """Annonce animée : montée de grade, promotion ou rétrogradation de rang classé.

    Les annonces arrivées pendant qu'une autre est affichée sont mises en file."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.text = ""
        self.title = "PROMOTION"
        self.subtitle = ""
        self.rank = None
        self.accent = COLORS["gold"]
        self.queue: list[tuple] = []
        self.effect = QGraphicsOpacityEffect(self)
        self.setGraphicsEffect(self.effect)
        self.anim = QPropertyAnimation(self.effect, b"opacity", self)
        self.anim.setDuration(600)
        self.hide()

    def announce(self, grade: str) -> None:
        """Montée de grade (XP)."""
        self.show_message(grade, "PROMOTION", "Félicitations, votre travail porte ses fruits.")

    def announce_rank(self, kind: str, label: str) -> None:
        """Changement de rang classé."""
        from modules.ranked import RankedState
        rank = RankedState.from_dict(self.window().ctx.db.get("ranked", None)).rank
        if kind == "promotion":
            self.show_message(label, "RANG SUPÉRIEUR", "Nouvelle division atteinte en classé.",
                              rank, COLORS["gold"])
        elif kind == "retrogradation":
            self.show_message(label, "RÉTROGRADATION", "Reprenez la main : chaque partie compte.",
                              rank, COLORS["orange"])
        else:
            self.show_message(label, "PLACEMENT TERMINÉ", "Votre rang classé de départ.",
                              rank, COLORS["gold"])

    def show_message(self, text: str, title: str, subtitle: str, rank=None,
                     accent: str | None = None) -> None:
        item = (text, title, subtitle, rank, accent or COLORS["gold"])
        if self.isVisible():
            self.queue.append(item)
            return
        self._display(item)

    def _display(self, item: tuple) -> None:
        self.text, self.title, self.subtitle, self.rank, self.accent = item
        self.setGeometry(self.parent().rect())
        self.raise_()
        self.show()
        self.anim.stop()
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.start()
        QTimer.singleShot(2800, self._fade_out)

    def _fade_out(self) -> None:
        self.anim.stop()
        self.anim.setStartValue(1.0)
        self.anim.setEndValue(0.0)
        self.anim.start()
        QTimer.singleShot(650, self._next)

    def _next(self) -> None:
        self.hide()
        if self.queue:
            self._display(self.queue.pop(0))

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        p.fillRect(self.rect(), QColor(0, 0, 0, 150))
        badge = self.rank is not None
        w, h = 620, 330 if badge else 230
        r = QRectF((self.width() - w) / 2, (self.height() - h) / 2, w, h)
        g = QLinearGradient(r.topLeft(), r.bottomLeft())
        g.setColorAt(0, QColor("#1E2622"))
        g.setColorAt(1, QColor("#0E1311"))
        p.setPen(QPen(QColor(self.accent), 3))
        p.setBrush(g)
        p.drawRoundedRect(r, 22, 22)
        y = r.top()
        if badge:
            from .rank_badge import paint_rank_badge
            paint_rank_badge(p, QRectF(r.center().x() - 60, y + 14, 120, 120), self.rank)
            y += 100
        f = QFont(TITLE_FONT)
        f.setPixelSize(22)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 6)
        p.setFont(f)
        p.setPen(QColor(self.accent) if badge else QColor(COLORS["text_dim"]))
        p.drawText(QRectF(r.left(), y + 36, w, 30), Qt.AlignCenter, self.title)
        f.setPixelSize(40)
        f.setBold(True)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 2)
        p.setFont(f)
        p.setPen(QColor(COLORS["gold_light"]))
        p.drawText(QRectF(r.left(), y + 82, w, 60), Qt.AlignCenter, self.text)
        f.setPixelSize(16)
        f.setBold(False)
        f.setLetterSpacing(QFont.AbsoluteSpacing, 0)
        p.setFont(f)
        p.setPen(QColor(COLORS["text"]))
        p.drawText(QRectF(r.left(), y + 160, w, 30), Qt.AlignCenter, self.subtitle)


class MainWindow(QMainWindow):
    def __init__(self, ctx: AppContext):
        super().__init__()
        self.ctx = ctx
        self.setWindowTitle(APP_NAME)
        self.setMinimumSize(1280, 760)
        root = QWidget()
        root.setObjectName("Root")
        lay = QVBoxLayout(root)
        lay.setContentsMargins(18, 14, 18, 14)
        self.stack = QStackedWidget()
        lay.addWidget(self.stack)
        self.setCentralWidget(root)
        self.screens: dict[str, QWidget] = {}
        self.overlay = PromotionOverlay(root)
        ctx.grade_up.connect(self.overlay.announce)
        ctx.rank_changed.connect(self.overlay.announce_rank)
        self._fade = None
        self.show_screen("menu")

    # --------------------------------------------------------- navigation
    def _create(self, key: str) -> QWidget:
        import importlib
        factories = {
            "menu": ("main_menu", "MainMenu"),
            "mental": ("training_screen", "MentalMathScreen"),
            "blackjack": ("blackjack_table", "BlackjackScreen"),
            "chips": ("chip_screen", "ChipScreen"),
            "multiplication": ("training_screen", "MultiplicationScreen"),
            "cards": ("training_screen", "CardTrainingScreen"),
            "exam": ("exam_screen", "ExamScreen"),
            "ranked": ("ranked_screen", "RankedScreen"),
            "stats": ("statistics_screen", "StatisticsScreen"),
            "settings": ("settings_screen", "SettingsScreen"),
        }
        mod_name, cls_name = factories[key]
        module = importlib.import_module(f"ui.{mod_name}")
        w = getattr(module, cls_name)(self.ctx)
        if key == "menu":
            w.open_module.connect(self.show_screen)
        else:
            w.back.connect(lambda: self.show_screen("menu"))
        return w

    def show_screen(self, key: str) -> None:
        if key not in self.screens:
            w = self._create(key)
            self.screens[key] = w
            self.stack.addWidget(w)
        w = self.screens[key]
        current = self.stack.currentWidget()
        if current is not None and current is not w and hasattr(current, "on_leave"):
            current.on_leave()
        self.stack.setCurrentWidget(w)
        if hasattr(w, "on_enter"):
            w.on_enter()
        self._fade_in(w)

    def _fade_in(self, w: QWidget) -> None:
        eff = QGraphicsOpacityEffect(w)
        w.setGraphicsEffect(eff)
        anim = QPropertyAnimation(eff, b"opacity", w)
        anim.setDuration(240)
        anim.setStartValue(0.0)
        anim.setEndValue(1.0)
        anim.setEasingCurve(QEasingCurve.OutCubic)
        # L'effet est retiré à la fin : il ralentirait l'affichage de la table.
        anim.finished.connect(lambda: w.setGraphicsEffect(None))
        anim.start()
        self._fade = anim

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.overlay.isVisible():
            self.overlay.setGeometry(self.centralWidget().rect())
