"""Écran d'accueil : les modules de formation et le profil de l'apprenti."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QPropertyAnimation, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QLinearGradient, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QFrame, QGraphicsDropShadowEffect, QGridLayout, QHBoxLayout,
                               QLabel, QProgressBar, QVBoxLayout, QWidget)

from config import APP_NAME, APP_SLOGAN, CHIP_BY_VALUE, COLORS, ChipSpec
from modules.cards import Card
from modules.progression import grade_for, objectives

from .graphics import paint_card, paint_chip
from .rank_badge import RankBadge, paint_rank_badge
from .theme import NUM_FONT, TITLE_FONT, font
from .widgets import Panel, StatTile, button, fmt_time, label

TILES = [
    ("ranked", "★", "Partie classée", "Gagnez des points de rang, de Cuivre à Champion."),
    ("mental", "01", "Calcul mental", "Additions, soustractions et paiements en euros, chronométrés."),
    ("blackjack", "02", "Simulateur blackjack", "Tenez la table : distribuez, annoncez, ramassez et payez."),
    ("chips", "03", "Distribution des jetons", "Composez et décomposez des montants avec le rack."),
    ("multiplication", "04", "Tables de multiplication", "x5, x8, x11, x17, x35 et paiements de roulette."),
    ("cards", "05", "Exercices avec les cartes", "36 cartes de l'As au 9 : 0 → 180 → 0."),
    ("exam", "06", "Mode examen", "25 questions mélangées en 12 minutes, note sur 100."),
    ("stats", "07", "Statistiques et progression", "Historique, courbes et tableaux de vos essais."),
    ("settings", "", "Réglages", "Règles de paiement du blackjack, son, animations."),
]


class Emblem(QWidget):
    """Emblème de l'académie : grand jeton noir et or."""

    def __init__(self, size: int = 86, parent=None):
        super().__init__(parent)
        self.setFixedSize(size, size)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = self.width() / 2 - 6
        spec = ChipSpec(0, "", "#141414", COLORS["gold"], COLORS["gold_light"])
        c = QPointF(self.width() / 2, self.height() / 2)
        paint_chip(p, c, r, spec)
        from .graphics import draw_suit
        draw_suit(p, QPointF(c.x(), c.y() - r * 0.08), r * 0.55, "♠", QColor(COLORS["gold"]))
        f = QFont(TITLE_FONT)
        f.setPixelSize(int(r * 0.24))
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(COLORS["gold_light"]))
        p.drawText(QRectF(c.x() - r, c.y() + r * 0.18, 2 * r, r * 0.4), Qt.AlignCenter, "CDA")


class ModuleTile(QFrame):
    """Tuile cliquable d'un module, avec illustration peinte et halo au survol."""
    clicked = Signal(str)

    def __init__(self, key: str, num: str, title: str, desc: str, parent=None):
        super().__init__(parent)
        self.key, self.num, self.title, self.desc = key, num, title, desc
        self.hover = False
        self.rank = None            # insigne affiché sur la tuile « Partie classée »
        self.setCursor(Qt.PointingHandCursor)
        self.setMinimumSize(220, 190)
        self.shadow = QGraphicsDropShadowEffect(self)
        self.shadow.setOffset(0, 6)
        self.shadow.setColor(QColor(0, 0, 0, 160))
        self.shadow.setBlurRadius(18)
        self.setGraphicsEffect(self.shadow)
        self.anim = QPropertyAnimation(self.shadow, b"blurRadius", self)
        self.anim.setDuration(180)
        self.setToolTip(desc)

    def enterEvent(self, e):
        self.hover = True
        self.shadow.setColor(QColor(212, 175, 55, 150))
        self.anim.stop()
        self.anim.setEndValue(34)
        self.anim.start()
        self.update()

    def leaveEvent(self, e):
        self.hover = False
        self.shadow.setColor(QColor(0, 0, 0, 160))
        self.anim.stop()
        self.anim.setEndValue(18)
        self.anim.start()
        self.update()

    def mouseReleaseEvent(self, e):
        if e.button() == Qt.LeftButton and self.rect().contains(e.position().toPoint()):
            self.clicked.emit(self.key)

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(2, 2, -2, -2)
        g = QLinearGradient(r.topLeft(), r.bottomRight())
        g.setColorAt(0, QColor("#1D2723" if self.hover else "#18201C"))
        g.setColorAt(1, QColor("#0F1513"))
        p.setPen(QPen(QColor(COLORS["gold"] if self.hover else COLORS["border"]), 1.5))
        p.setBrush(g)
        p.drawRoundedRect(r, 16, 16)
        # Filet doré en haut
        p.setPen(QPen(QColor(COLORS["gold_dark"]), 2))
        p.drawLine(QPointF(r.left() + 18, r.top() + 1.5), QPointF(r.left() + 70, r.top() + 1.5))
        # Illustration
        icon = QRectF(r.left() + 16, r.top() + 18, r.width() - 32, min(r.height() * 0.5, 190))
        self._paint_icon(p, icon)
        # Numéro et titre
        if self.num:
            f = QFont(NUM_FONT)
            f.setPixelSize(13)
            f.setBold(True)
            p.setFont(f)
            p.setPen(QColor(COLORS["orange"]))
            p.drawText(QRectF(r.right() - 50, r.top() + 12, 36, 20), Qt.AlignRight, self.num)
        f = QFont(TITLE_FONT)
        f.setPixelSize(17)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(COLORS["gold_light"] if self.hover else COLORS["text"]))
        top = icon.bottom() + 14
        title_rect = p.boundingRect(QRectF(r.left() + 16, top, r.width() - 32, 60),
                                    Qt.TextWordWrap | Qt.AlignLeft, self.title)
        p.drawText(title_rect, Qt.TextWordWrap | Qt.AlignLeft, self.title)
        top = title_rect.bottom() - 22
        f = QFont("Segoe UI")
        f.setPixelSize(12)
        p.setFont(f)
        p.setPen(QColor(COLORS["text_dim"]))
        p.drawText(QRectF(r.left() + 16, top + 26, r.width() - 32, r.bottom() - top - 30),
                   Qt.TextWordWrap | Qt.AlignTop, self.desc)

    def _paint_icon(self, p: QPainter, r: QRectF) -> None:
        c = r.center()
        h = r.height()
        k = self.key
        if k == "ranked":
            side = min(r.height() * 1.15, r.width())
            paint_rank_badge(p, QRectF(c.x() - side / 2, c.y() - side / 2, side, side), self.rank)
        elif k == "blackjack":
            cw, ch = h * 0.62, h * 0.88
            p.save()
            p.translate(c.x() - cw * 0.3, c.y())
            p.rotate(-10)
            paint_card(p, QRectF(-cw / 2, -ch / 2, cw, ch), Card(1, "♠"))
            p.restore()
            p.save()
            p.translate(c.x() + cw * 0.3, c.y())
            p.rotate(8)
            paint_card(p, QRectF(-cw / 2, -ch / 2, cw, ch), Card(13, "♥"))
            p.restore()
        elif k == "cards":
            cw, ch = h * 0.58, h * 0.84
            for i, card in enumerate([Card(3, "♦"), Card(7, "♣"), Card(9, "♥")]):
                p.save()
                p.translate(c.x() + (i - 1) * cw * 0.45, c.y() + abs(i - 1) * 4)
                p.rotate((i - 1) * 14)
                paint_card(p, QRectF(-cw / 2, -ch / 2, cw, ch), card)
                p.restore()
        elif k == "chips":
            for i, v in enumerate([500, 2500, 10000]):
                for j in range(3 - abs(i - 1)):
                    paint_chip(p, QPointF(c.x() + (i - 1) * h * 0.52, c.y() + h * 0.18 - j * h * 0.1),
                               h * 0.27, CHIP_BY_VALUE[v], shadow=j == 0)
        elif k == "settings":
            p.save()
            p.translate(c)
            p.setPen(Qt.NoPen)
            p.setBrush(QColor(COLORS["gold_dark"]))
            for i in range(8):
                p.save()
                p.rotate(i * 45)
                p.drawRoundedRect(QRectF(-h * 0.08, -h * 0.42, h * 0.16, h * 0.2), 3, 3)
                p.restore()
            p.setBrush(QColor(COLORS["gold"]))
            p.drawEllipse(QPointF(0, 0), h * 0.3, h * 0.3)
            p.setBrush(QColor("#18201C"))
            p.drawEllipse(QPointF(0, 0), h * 0.12, h * 0.12)
            p.restore()
        elif k == "stats":
            bars = [0.35, 0.55, 0.45, 0.75, 0.9]
            bw = h * 0.16
            x0 = c.x() - len(bars) * bw * 0.8
            for i, v in enumerate(bars):
                br = QRectF(x0 + i * bw * 1.6, r.bottom() - v * h * 0.9, bw, v * h * 0.9)
                g = QLinearGradient(br.topLeft(), br.bottomLeft())
                g.setColorAt(0, QColor(COLORS["gold_light"]))
                g.setColorAt(1, QColor(COLORS["gold_dark"]))
                p.setPen(Qt.NoPen)
                p.setBrush(g)
                p.drawRoundedRect(br, 3, 3)
            path = QPainterPath()
            for i, v in enumerate(bars):
                pt = QPointF(x0 + i * bw * 1.6 + bw / 2, r.bottom() - v * h * 0.9 - 8)
                path.moveTo(pt) if i == 0 else path.lineTo(pt)
            p.setPen(QPen(QColor(COLORS["orange"]), 2.5))
            p.setBrush(Qt.NoBrush)
            p.drawPath(path)
        elif k == "exam":
            p.setPen(Qt.NoPen)
            p.setBrush(QColor("#8E1B22"))
            ribbon = QPainterPath()
            ribbon.moveTo(c.x() - h * 0.2, c.y())
            ribbon.lineTo(c.x() - h * 0.3, r.bottom())
            ribbon.lineTo(c.x() - h * 0.15, r.bottom() - h * 0.1)
            ribbon.lineTo(c.x(), r.bottom())
            ribbon.lineTo(c.x() + h * 0.15, r.bottom() - h * 0.1)
            ribbon.lineTo(c.x() + h * 0.3, r.bottom())
            ribbon.lineTo(c.x() + h * 0.2, c.y())
            p.drawPath(ribbon)
            spec = ChipSpec(0, "100", "#C9A227", "#FFF3C4", "#3A2A05")
            paint_chip(p, QPointF(c.x(), c.y() - h * 0.08), h * 0.36, spec)
        else:  # mental, multiplication : symboles typographiques
            f = QFont(NUM_FONT)
            f.setPixelSize(int(h * 0.62))
            f.setBold(True)
            p.setFont(f)
            text = "+ −" if k == "mental" else "× 35"
            p.setPen(QColor(0, 0, 0, 120))
            p.drawText(r.translated(2, 3), Qt.AlignCenter, text)
            g = QLinearGradient(r.topLeft(), r.bottomLeft())
            g.setColorAt(0, QColor(COLORS["gold_light"]))
            g.setColorAt(1, QColor(COLORS["gold_dark"]))
            p.setPen(QPen(g, 1))
            p.drawText(r, Qt.AlignCenter, text)


class MainMenu(QWidget):
    open_module = Signal(str)

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        ctx.xp_changed.connect(self.refresh)
        outer = QVBoxLayout(self)
        outer.setContentsMargins(6, 4, 6, 4)
        outer.setSpacing(16)

        # ---- En-tête
        head = QHBoxLayout()
        head.setSpacing(18)
        head.addWidget(Emblem())
        col = QVBoxLayout()
        col.setSpacing(2)
        t = label(APP_NAME, "Title")
        t.setStyleSheet("font-size: 28pt; letter-spacing: 5px;")
        col.addStretch(1)
        col.addWidget(t)
        s = label(f"« {APP_SLOGAN} »", "Subtitle")
        s.setStyleSheet(f"font-family: Georgia; font-style: italic; font-size: 12.5pt;"
                        f"color: {COLORS['orange']};")
        col.addWidget(s)
        col.addStretch(1)
        head.addLayout(col)
        head.addStretch(1)
        hcol = QVBoxLayout()
        hcol.setSpacing(0)
        hcol.addStretch(1)
        self.rank_head = label("", "Section")
        self.rank_head.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        hcol.addWidget(self.rank_head)
        self.grade_head = label("", "Dim")
        self.grade_head.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        hcol.addWidget(self.grade_head)
        hcol.addStretch(1)
        head.addLayout(hcol)
        self.head_badge = RankBadge(78)
        head.addWidget(self.head_badge)
        outer.addLayout(head)

        sep = QFrame()
        sep.setFixedHeight(1)
        sep.setStyleSheet(f"background: qlineargradient(x1:0,y1:0,x2:1,y2:0, stop:0 transparent,"
                          f" stop:0.2 {COLORS['gold_dark']}, stop:0.8 {COLORS['gold_dark']},"
                          " stop:1 transparent);")
        outer.addWidget(sep)

        body = QHBoxLayout()
        body.setSpacing(20)
        grid = QGridLayout()
        grid.setSpacing(14)
        self.tiles: dict[str, ModuleTile] = {}
        for i, (key, num, title, desc) in enumerate(TILES):
            tile = ModuleTile(key, num, title, desc)
            tile.setMinimumSize(220, 170)
            tile.clicked.connect(self.open_module.emit)
            self.tiles[key] = tile
            grid.addWidget(tile, i // 3, i % 3)
        body.addLayout(grid, 3)

        # ---- Profil
        prof = Panel(gold=True)
        prof.setMinimumWidth(340)
        prof.setMaximumWidth(400)
        prof.lay.addWidget(label("PROFIL DE L'APPRENTI", "Dim"))
        self.grade_lbl = label("", "Section")
        self.grade_lbl.setStyleSheet("font-size: 19pt;")
        prof.lay.addWidget(self.grade_lbl)
        self.xp_bar = QProgressBar()
        self.xp_bar.setRange(0, 1000)
        self.xp_bar.setFixedHeight(12)
        prof.lay.addWidget(self.xp_bar)
        self.xp_lbl = label("", "Dim", wrap=True)
        prof.lay.addWidget(self.xp_lbl)
        prof.lay.addSpacing(4)
        prof.lay.addWidget(label("RANG CLASSÉ", "Dim"))
        rrow = QHBoxLayout()
        self.prof_badge = RankBadge(58)
        rrow.addWidget(self.prof_badge)
        rcol = QVBoxLayout()
        rcol.setSpacing(0)
        self.rank_lbl = label("", "Section")
        self.rank_lbl.setStyleSheet("font-size: 15pt;")
        rcol.addWidget(self.rank_lbl)
        self.rank_bar = QProgressBar()
        self.rank_bar.setRange(0, 1000)
        self.rank_bar.setFixedHeight(8)
        rcol.addWidget(self.rank_bar)
        self.rank_info = label("", "Dim")
        rcol.addWidget(self.rank_info)
        rrow.addLayout(rcol, 1)
        prof.lay.addLayout(rrow)
        tiles = QGridLayout()
        tiles.setSpacing(8)
        self.t_success = StatTile("Exercices réussis")
        self.t_rate = StatTile("Taux de réussite")
        self.t_best = StatTile("Meilleur temps")
        self.t_xp = StatTile("Expérience")
        self.t_days = StatTile("Jours d'affilée")
        self.t_tries = StatTile("Essais")
        for i, t in enumerate([self.t_success, self.t_rate, self.t_best, self.t_xp,
                               self.t_days, self.t_tries]):
            tiles.addWidget(t, i // 2, i % 2)
        prof.lay.addLayout(tiles)
        prof.lay.addSpacing(6)
        prof.lay.addWidget(label("OBJECTIFS DE FORMATION", "Dim"))
        self.obj_box = QVBoxLayout()
        self.obj_box.setSpacing(5)
        prof.lay.addLayout(self.obj_box)
        prof.lay.addStretch(1)
        body.addWidget(prof, 1)
        outer.addLayout(body, 1)
        self.refresh()

    def on_enter(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        db = self.ctx.db
        s = db.summary()
        g = grade_for(s["xp"])
        self.grade_lbl.setText(g.name)
        self.grade_head.setText(f"{g.name}  ·  {s['xp']} XP")
        self._refresh_rank()
        self.xp_bar.setValue(int(g.progress * 1000))
        if g.next_floor:
            self.xp_lbl.setText(f"{s['xp']} XP — encore {g.next_floor - s['xp']} XP pour "
                                f"« {g.next_name} »")
        else:
            self.xp_lbl.setText(f"{s['xp']} XP — grade maximal atteint")
        self.t_success.set_value(str(s["successes"]))
        self.t_rate.set_value(f"{s['rate']:.0f} %" if s["attempts"] else "—")
        self.t_best.set_value(fmt_time(s["best_time"]) if s["best_time"] else "—")
        self.t_xp.set_value(str(s["xp"]))
        self.t_days.set_value(str(self.ctx.days_streak()))
        self.t_tries.set_value(str(s["attempts"]))
        while self.obj_box.count():
            it = self.obj_box.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        for text, done in objectives(db):
            lb = QLabel(("✔  " if done else "○  ") + text)
            lb.setWordWrap(True)
            lb.setStyleSheet(f"color: {COLORS['ok'] if done else COLORS['text']};"
                             "font-size: 10pt;")
            self.obj_box.addWidget(lb)

    def _refresh_rank(self) -> None:
        from modules.ranked import DIVISION_RP, PLACEMENT_MATCHES
        st = self.ctx.ranked_state()
        rank = st.rank
        for w in (self.head_badge, self.prof_badge):
            w.set_rank(rank)
        self.tiles["ranked"].rank = rank
        self.tiles["ranked"].update()
        if rank is None:
            n = len(st.placement)
            self.rank_head.setText("Non classé")
            self.rank_lbl.setText("Non classé")
            self.rank_lbl.setStyleSheet("font-size: 15pt;")
            self.rank_bar.setValue(int(n / PLACEMENT_MATCHES * 1000))
            self.rank_info.setText(f"Placement {n} / {PLACEMENT_MATCHES}")
            return
        self.rank_head.setText(f"{rank.label}  ·  {st.rp} PR")
        self.rank_head.setStyleSheet(f"color: {rank.color};")
        self.rank_lbl.setText(rank.label)
        self.rank_lbl.setStyleSheet(f"font-size: 15pt; color: {rank.color};")
        self.rank_bar.setValue(int(rank.progress * 1000))
        if rank.next_floor is None:
            self.rank_info.setText(f"{st.rp} PR · rang maximal")
        else:
            self.rank_info.setText(f"{st.rp - rank.floor} / {DIVISION_RP} PR vers {rank.next_label}")
