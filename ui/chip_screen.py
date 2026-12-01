"""Module « Distribution et composition des jetons ».

- Composition : composer un montant avec le rack (clic ou glisser-déposer).
- Décomposition : annoncer la valeur totale d'une pile de jetons.
"""
from __future__ import annotations

import random
from collections import Counter

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor
from PySide6.QtWidgets import (QHBoxLayout, QListWidget, QListWidgetItem, QStackedWidget,
                               QVBoxLayout, QWidget)

from config import COLORS, format_euros, parse_euros
from modules import chip_training as ct

from .training_screen import AnswerEdit
from .widgets import (ChipPileWidget, ChipTable, Chronometer, Feedback, Panel, ScoreBadge,
                      ScreenHeader, Segmented, StatTile, button, fmt_time, label)


class ChipScreen(QWidget):
    back = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.rng = random.Random()
        self.running = False
        self.items: list = []
        self.idx = 0

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 4, 6, 4)
        root.setSpacing(14)
        header = ScreenHeader("Distribution des jetons",
                              "Composez vite, avec les bons jetons : le moins possible")
        header.back.connect(self._go_back)
        self.score = ScoreBadge()
        self.chrono = Chronometer()
        header.right.addWidget(self.score)
        header.right.addWidget(self.chrono)
        root.addWidget(header)
        body = QHBoxLayout()
        body.setSpacing(16)
        root.addLayout(body, 1)

        left = Panel()
        left.setFixedWidth(300)
        left.lay.addWidget(label("MODE", "Dim"))
        self.mode_seg = Segmented([("compose", "Composition"), ("decompose", "Décomposition")])
        left.lay.addWidget(self.mode_seg)
        left.lay.addSpacing(8)
        left.lay.addWidget(label("NIVEAU", "Dim"))
        self.level_seg = Segmented(list(ct.LEVELS.items()))
        self.level_seg.layout().setDirection(QVBoxLayout.TopToBottom)
        left.lay.addWidget(self.level_seg)
        info = label("Composition : cliquez un jeton du rack (ou glissez-le) pour le poser dans "
                     "la zone de paiement. Cliquez un jeton posé pour le reprendre.\n\n"
                     "Un montant exact avec trop de jetons est accepté, mais signalé : au "
                     "casino, on paie avec le moins de jetons possible.\n\n"
                     "Aux niveaux 3 et 4, le compteur du montant posé est masqué.",
                     "Dim", wrap=True)
        info.setStyleSheet("font-size: 9.5pt;")
        left.lay.addWidget(info)
        left.lay.addStretch(1)
        self.start_btn = button("Commencer la série", "Primary")
        self.start_btn.setMinimumHeight(48)
        self.start_btn.clicked.connect(self.start)
        left.lay.addWidget(self.start_btn)
        body.addWidget(left)

        center = Panel(gold=True)
        top = QHBoxLayout()
        self.progress_lbl = label("", "Dim")
        top.addWidget(self.progress_lbl)
        top.addStretch(1)
        self.live_lbl = label("", "Dim")
        top.addWidget(self.live_lbl)
        center.lay.addLayout(top)
        self.prompt = label("Choisissez un mode et un niveau, puis « Commencer la série ».",
                            "Question", wrap=True, align=Qt.AlignCenter)
        self.prompt.setStyleSheet("font-size: 22pt;")
        center.lay.addWidget(self.prompt)
        self.pages = QStackedWidget()
        # Page composition
        cp = QWidget()
        cl = QVBoxLayout(cp)
        cl.setContentsMargins(0, 0, 0, 0)
        self.table = ChipTable(ctx.sound)
        self.table.changed.connect(self._live)
        cl.addWidget(self.table, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.clear_btn = button("Effacer", "Ghost")
        self.clear_btn.clicked.connect(self.table.clear)
        row.addWidget(self.clear_btn)
        self.pay_btn = button("Valider le paiement ⏎", "Primary")
        self.pay_btn.setMinimumHeight(46)
        self.pay_btn.setShortcut("Return")
        self.pay_btn.clicked.connect(self.validate)
        row.addWidget(self.pay_btn)
        row.addStretch(1)
        cl.addLayout(row)
        self.pages.addWidget(cp)
        # Page décomposition
        dp = QWidget()
        dl = QVBoxLayout(dp)
        dl.setContentsMargins(0, 0, 0, 0)
        self.pile = ChipPileWidget()
        dl.addWidget(self.pile, 1)
        drow = QHBoxLayout()
        drow.addStretch(1)
        self.answer = AnswerEdit("Valeur en €")
        self.answer.returnPressed.connect(self.validate)
        drow.addWidget(self.answer)
        ok = button("Valider ⏎", "Primary")
        ok.setMinimumHeight(58)
        ok.clicked.connect(self.validate)
        drow.addWidget(ok)
        drow.addStretch(1)
        dl.addLayout(drow)
        self.pages.addWidget(dp)
        # Page bilan
        rp = QWidget()
        rl = QVBoxLayout(rp)
        rl.addStretch(1)
        self.res_score = label("", "Big", align=Qt.AlignCenter)
        self.res_score.setStyleSheet(f"font-size: 44pt; color: {COLORS['gold_light']};")
        rl.addWidget(self.res_score)
        tiles = QHBoxLayout()
        self.r_time = StatTile("Temps total")
        self.r_chips = StatTile("Paiements optimaux")
        self.r_xp = StatTile("XP gagnée")
        for t in (self.r_time, self.r_chips, self.r_xp):
            tiles.addWidget(t)
        rl.addLayout(tiles)
        again = button("Rejouer", "Primary")
        again.clicked.connect(self.start)
        rl.addWidget(again, 0, Qt.AlignCenter)
        rl.addStretch(2)
        self.pages.addWidget(rp)
        center.lay.addWidget(self.pages, 1)
        self.feedback = Feedback()
        center.lay.addWidget(self.feedback)
        body.addWidget(center, 1)

        right = Panel()
        right.setFixedWidth(320)
        right.lay.addWidget(label("CORRECTIONS", "Dim"))
        self.history = QListWidget()
        self.history.setWordWrap(True)
        right.lay.addWidget(self.history, 1)
        body.addWidget(right)
        self.table.set_interactive(False)
        self.score.set_score(0, 0)

    # ------------------------------------------------------------------
    def start(self) -> None:
        self.mode = self.mode_seg.value()
        self.level = self.level_seg.value()
        n = ct.SERIES_LENGTH
        if self.mode == "compose":
            self.items = [ct.random_amount(self.level, self.rng) for _ in range(n)]
        else:
            self.items = [ct.random_stack(self.level, self.rng) for _ in range(n)]
        self.idx = self.correct = self.errors = self.optimal = 0
        self.history.clear()
        self.score.set_score(0, 0)
        self.chrono.reset()
        self.chrono.start()
        self.running = True
        self.mode_seg.setEnabled(False)
        self.level_seg.setEnabled(False)
        self.start_btn.setEnabled(False)
        self.pages.setCurrentIndex(0 if self.mode == "compose" else 1)
        self._show()

    def _show(self) -> None:
        self.progress_lbl.setText(f"Montant {self.idx + 1} / {len(self.items)}")
        self.feedback.show_message("", "info")
        if self.mode == "compose":
            amount = self.items[self.idx]
            self.prompt.setText(f"Composez  {format_euros(amount)}")
            self.table.clear()
            self.table.set_interactive(True)
            self.pay_btn.setEnabled(True)
            self._live(0)
        else:
            self.prompt.setText("Quelle est la valeur de cette pile ?")
            self.pile.set_values(self.items[self.idx])
            self.answer.clear()
            self.answer.setEnabled(True)
            self.answer.setFocus()
            self.live_lbl.setText("")

    def _live(self, total: int) -> None:
        if self.running and self.mode == "compose" and self.level <= 2:
            self.live_lbl.setText(f"Posé : {format_euros(total)}")
        else:
            self.live_lbl.setText("")

    def validate(self) -> None:
        if not self.running:
            return
        if self.mode == "compose":
            if not self.pay_btn.isEnabled():
                return
            target = self.items[self.idx]
            chk = ct.check_payment(target, self.table.values())
            ok = chk.exact
            kind = "ok" if ok and chk.adapted else ("warn" if ok else "ko")
            self.feedback.show_message(("✔  " if ok else "✘  ") + chk.message, kind)
            if ok and chk.given_count <= chk.optimal_count:
                self.optimal += 1
            text = f"{format_euros(target)} → {ct.describe(self.table.values())}"
            if not ok:
                text += f"\n   conseillé : {ct.describe(chk.optimal)}"
            self.table.set_interactive(False)
            self.pay_btn.setEnabled(False)
            if not ok:
                QTimer.singleShot(1300, lambda: self.table.set_chips(
                    [v for v, k in chk.optimal.items() for _ in range(k)]))
        else:
            if not self.answer.isEnabled():
                return
            value = parse_euros(self.answer.text())
            if value is None:
                return
            stack = self.items[self.idx]
            target = ct.total(stack)
            ok = value == target
            msg = f"{ct.describe(dict(Counter(stack)))} = {format_euros(target)}"
            self.feedback.show_message(("✔  Exact ! " if ok else "✘  Erreur : ") + msg,
                                       "ok" if ok else "ko")
            text = f"{msg}" + ("" if ok else f"\n   vous : {format_euros(value)}")
            self.answer.setEnabled(False)
        self.correct += ok
        self.errors += not ok
        self.ctx.sound.play("ok" if ok else "error")
        it = QListWidgetItem(("✔ " if ok else "✘ ") + text)
        it.setForeground(QColor(COLORS["ok"] if ok else COLORS["ko"]))
        self.history.insertItem(0, it)
        self.score.set_score(self.correct, self.correct + self.errors)
        QTimer.singleShot(1100 if ok else 3200, self._next)

    def _next(self) -> None:
        if not self.running:
            return
        self.idx += 1
        if self.idx >= len(self.items):
            self._finish()
        else:
            self._show()

    def _finish(self) -> None:
        self.running = False
        duration = self.chrono.stop()
        n = len(self.items)
        xp = self.ctx.record("chips", self.mode, self.level, duration, self.correct,
                             self.errors, self.correct / n >= 0.8, self.correct, 12.0 * n,
                             {"optimal": self.optimal})
        self.res_score.setText(f"{self.correct} / {n}")
        self.r_time.set_value(fmt_time(duration))
        self.r_chips.set_value(f"{self.optimal} / {n}" if self.mode == "compose" else "—")
        self.r_xp.set_value(f"+{xp}")
        self.prompt.setText("Série terminée")
        self.progress_lbl.setText("")
        self.live_lbl.setText("")
        self.pages.setCurrentIndex(2)
        self.mode_seg.setEnabled(True)
        self.level_seg.setEnabled(True)
        self.start_btn.setEnabled(True)

    def _go_back(self) -> None:
        self.on_leave()
        self.back.emit()

    def on_leave(self) -> None:
        self.running = False
        self.chrono.reset()
        self.table.clear()
        self.table.set_interactive(False)
        self.mode_seg.setEnabled(True)
        self.level_seg.setEnabled(True)
        self.start_btn.setEnabled(True)

    def demo(self, action: str) -> None:
        if action == "decompose":
            self.mode_seg.set_value("decompose")
        self.start()
        if action != "decompose":
            for v in [10000, 5000, 2500, 500]:
                self.table.add_chip(v)
