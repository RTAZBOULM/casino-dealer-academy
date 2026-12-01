"""Statistiques et progression : chiffres clés, courbes, historique, tableaux des essais."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPainterPath, QPen
from PySide6.QtWidgets import (QHBoxLayout, QHeaderView, QTableWidget, QTableWidgetItem,
                               QTabWidget, QVBoxLayout, QWidget)

from config import COLORS, MODULES
from modules import card_training
from modules.progression import grade_for

from .theme import NUM_FONT
from .widgets import (Panel, PerfTable, ScreenHeader, Segmented, StatTile, fmt_time, label)


class LineChart(QWidget):
    """Courbe simple dessinée à la main (aucune dépendance)."""

    def __init__(self, title: str, color: str, unit: str = "", y_max: float | None = None,
                 parent=None):
        super().__init__(parent)
        self.title, self.color, self.unit, self.y_max = title, color, unit, y_max
        self.values: list[float] = []
        self.setMinimumHeight(210)

    def set_values(self, values: list[float]) -> None:
        self.values = values
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(self.rect()).adjusted(46, 30, -14, -26)
        f = QFont("Segoe UI")
        f.setPixelSize(13)
        p.setFont(f)
        p.setPen(QColor(COLORS["gold_light"]))
        p.drawText(QRectF(8, 4, self.width(), 22), Qt.AlignLeft, self.title)
        vals = self.values
        top = self.y_max or (max(vals) * 1.15 if vals else 1) or 1
        p.setPen(QPen(QColor(COLORS["border"]), 1))
        f.setPixelSize(11)
        p.setFont(f)
        for i in range(5):
            y = r.bottom() - i * r.height() / 4
            p.setPen(QPen(QColor(COLORS["border"]), 1, Qt.DashLine))
            p.drawLine(QPointF(r.left(), y), QPointF(r.right(), y))
            p.setPen(QColor(COLORS["text_dim"]))
            p.drawText(QRectF(0, y - 8, 40, 16), Qt.AlignRight | Qt.AlignVCenter,
                       f"{top * i / 4:.0f}{self.unit}")
        if not vals:
            p.setPen(QColor(COLORS["text_dim"]))
            p.drawText(r, Qt.AlignCenter, "Pas encore de données")
            return
        n = len(vals)
        pts = [QPointF(r.left() + (i / max(1, n - 1)) * r.width() if n > 1 else r.center().x(),
                       r.bottom() - min(v, top) / top * r.height()) for i, v in enumerate(vals)]
        area = QPainterPath(QPointF(pts[0].x(), r.bottom()))
        for pt in pts:
            area.lineTo(pt)
        area.lineTo(QPointF(pts[-1].x(), r.bottom()))
        c = QColor(self.color)
        c.setAlpha(40)
        p.setPen(Qt.NoPen)
        p.setBrush(c)
        p.drawPath(area)
        path = QPainterPath(pts[0])
        for pt in pts[1:]:
            path.lineTo(pt)
        p.setPen(QPen(QColor(self.color), 2.5))
        p.setBrush(Qt.NoBrush)
        p.drawPath(path)
        p.setBrush(QColor(self.color))
        for pt in pts:
            p.drawEllipse(pt, 3.5, 3.5)
        p.setPen(QColor(COLORS["text_dim"]))
        p.drawText(QRectF(r.left(), r.bottom() + 4, r.width(), 18), Qt.AlignCenter,
                   f"{n} derniers essais (du plus ancien au plus récent)")


class StatisticsScreen(QWidget):
    back = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 4, 6, 4)
        root.setSpacing(12)
        header = ScreenHeader("Statistiques et progression", "Mesurez votre exactitude, votre "
                              "vitesse et votre régularité")
        header.back.connect(self.back.emit)
        root.addWidget(header)

        tiles = QHBoxLayout()
        self.t_grade = StatTile("Grade")
        self.t_xp = StatTile("Expérience")
        self.t_tries = StatTile("Essais")
        self.t_rate = StatTile("Taux de réussite")
        self.t_days = StatTile("Jours d'affilée")
        self.t_best = StatTile("Record exercice 3")
        for t in (self.t_grade, self.t_xp, self.t_tries, self.t_rate, self.t_days, self.t_best):
            tiles.addWidget(t)
        root.addLayout(tiles)

        body = QHBoxLayout()
        body.setSpacing(14)
        root.addLayout(body, 1)
        left = Panel()
        short = {"mental": "Calcul", "blackjack": "Blackjack", "chips": "Jetons",
                 "multiplication": "Tables", "cards": "Cartes", "exam": "Examen", "ranked": "Classé"}
        opts = [("all", "Tous")] + [(k, short[k]) for k in MODULES]
        self.filter = Segmented(opts, "all")
        self.filter.changed.connect(lambda _: self.refresh())
        left.lay.addWidget(self.filter)
        charts = QHBoxLayout()
        self.acc_chart = LineChart("Exactitude par essai", COLORS["gold"], " %", 100)
        self.time_chart = LineChart("Durée par essai", COLORS["orange"], " s")
        charts.addWidget(self.acc_chart)
        charts.addWidget(self.time_chart)
        left.lay.addLayout(charts)
        left.lay.addWidget(label("HISTORIQUE", "Section"))
        self.history = QTableWidget(0, 8)
        self.history.setHorizontalHeaderLabels(["Date", "Module", "Exercice", "Niveau", "Temps",
                                                "Score", "Résultat", "XP"])
        self.history.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.history.verticalHeader().setVisible(False)
        self.history.setEditTriggers(QTableWidget.NoEditTriggers)
        self.history.setAlternatingRowColors(True)
        left.lay.addWidget(self.history, 1)
        body.addWidget(left, 1)

        right = Panel()
        right.setFixedWidth(360)
        right.lay.addWidget(label("PAR MODULE", "Section"))
        self.by_module = QTableWidget(len(MODULES), 4)
        self.by_module.setHorizontalHeaderLabels(["Module", "Essais", "Taux", "XP"])
        self.by_module.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.by_module.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.by_module.verticalHeader().setVisible(False)
        self.by_module.setEditTriggers(QTableWidget.NoEditTriggers)
        self.by_module.setFixedHeight(228)
        right.lay.addWidget(self.by_module)
        right.lay.addWidget(label("TABLEAUX DES ESSAIS (CARTES)", "Section"))
        self.tabs = QTabWidget()
        self.perf = {}
        for key in card_training.EXERCISES:
            t = PerfTable()
            self.perf[key] = t
            self.tabs.addTab(t, key.replace("ex", "Ex. "))
        right.lay.addWidget(self.tabs, 1)
        body.addWidget(right)

    def on_enter(self) -> None:
        self.refresh()

    def refresh(self) -> None:
        db = self.ctx.db
        s = db.summary()
        g = grade_for(s["xp"])
        self.t_grade.set_value(g.name)
        self.t_xp.set_value(str(s["xp"]))
        self.t_tries.set_value(str(s["attempts"]))
        self.t_rate.set_value(f"{s['rate']:.0f} %" if s["attempts"] else "—")
        self.t_days.set_value(str(self.ctx.days_streak()))
        best = [a["duration"] for a in db.attempts("cards", "ex3") if a["success"]]
        self.t_best.set_value(fmt_time(min(best)) if best else "—")

        mod = self.filter.value()
        rows = db.attempts(None if mod == "all" else mod, limit=300)
        recent = list(reversed(rows[:30]))
        self.acc_chart.set_values([
            100 * r["correct"] / (r["correct"] + r["errors"]) if r["correct"] + r["errors"] else 0
            for r in recent])
        self.time_chart.set_values([r["duration"] for r in recent])
        self.history.setRowCount(len(rows))
        for i, r in enumerate(rows):
            total = r["correct"] + r["errors"]
            cells = [r["created_at"].replace("T", " ")[:16], MODULES.get(r["module"], r["module"]),
                     r["exercise"], str(r["level"]), fmt_time(r["duration"]),
                     f"{r['correct']}/{total}", "OK" if r["success"] else "KO", f"+{r['xp']}"]
            for c, v in enumerate(cells):
                it = QTableWidgetItem(v)
                it.setTextAlignment(Qt.AlignCenter)
                if c == 6:
                    it.setForeground(QColor(COLORS["ok"] if r["success"] else COLORS["ko"]))
                self.history.setItem(i, c, it)
        for i, (key, name) in enumerate(MODULES.items()):
            rs = db.attempts(key)
            c = sum(r["correct"] for r in rs)
            e = sum(r["errors"] for r in rs)
            vals = [name, str(len(rs)), f"{100 * c / (c + e):.0f} %" if c + e else "—",
                    str(sum(r["xp"] for r in rs))]
            for col, v in enumerate(vals):
                it = QTableWidgetItem(v)
                it.setTextAlignment(Qt.AlignCenter if col else Qt.AlignLeft | Qt.AlignVCenter)
                self.by_module.setItem(i, col, it)
        for key, table in self.perf.items():
            table.load(db.attempts("cards", key, newest_first=False))
