"""Mode examen : 25 questions mélangées en 12 minutes, puis bilan détaillé."""
from __future__ import annotations

import random
import time

from PySide6.QtCore import QRectF, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QHBoxLayout, QListWidget, QListWidgetItem, QProgressBar,
                               QStackedWidget, QVBoxLayout, QWidget)

from config import COLORS, format_euros
from modules import exam as ex
from modules.questions import Question

from .theme import NUM_FONT, TITLE_FONT
from .training_screen import AnswerEdit
from .widgets import (CardWidget, ChipPileWidget, ChipTable, Panel, ScreenHeader, StatTile,
                      button, fmt_time, label)

VERDICT_COLORS = {"Maîtrisé": COLORS["ok"], "En progression": COLORS["orange"],
                  "Insuffisant": COLORS["ko"]}


class ScoreRing(QWidget):
    """Anneau de score sur 100."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.score = 0
        self.color = COLORS["gold"]
        self.setFixedSize(220, 220)

    def set_score(self, score: int, color: str) -> None:
        self.score, self.color = score, color
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.Antialiasing)
        r = QRectF(14, 14, self.width() - 28, self.height() - 28)
        p.setPen(QPen(QColor("#1E2723"), 16))
        p.drawEllipse(r)
        pen = QPen(QColor(self.color), 16)
        pen.setCapStyle(Qt.RoundCap)
        p.setPen(pen)
        p.drawArc(r, 90 * 16, -int(self.score / 100 * 360 * 16))
        f = QFont(NUM_FONT)
        f.setPixelSize(60)
        f.setBold(True)
        p.setFont(f)
        p.setPen(QColor(COLORS["text"]))
        p.drawText(r.adjusted(0, -16, 0, 0), Qt.AlignCenter, str(self.score))
        f.setPixelSize(18)
        f.setBold(False)
        p.setFont(f)
        p.setPen(QColor(COLORS["text_dim"]))
        p.drawText(r.adjusted(0, 70, 0, 0), Qt.AlignCenter, "/ 100")


class ExamScreen(QWidget):
    """Épreuve chronométrée. Les sous-classes (partie classée) redéfinissent
    `duration`, `_make_questions`, `_build_intro`, `_build_report` et `_on_report`."""
    back = Signal()
    screen_title = "Mode examen"
    screen_subtitle = "Examen de fin de formation : 25 questions, 12 minutes"

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.rng = random.Random()
        self.running = False
        self.duration = ex.DURATION
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 4, 6, 4)
        root.setSpacing(14)
        header = ScreenHeader(self.screen_title, self.screen_subtitle)
        header.back.connect(self._go_back)
        self.time_lbl = label(fmt_time(self.duration)[:5], "Big")
        self.time_lbl.setStyleSheet(f"font-size: 22pt; color: {COLORS['orange']};")
        header.right.addWidget(self.time_lbl)
        root.addWidget(header)
        self.pages = QStackedWidget()
        root.addWidget(self.pages, 1)

        self.pages.addWidget(self._build_intro())
        self.pages.addWidget(self._build_question_page())
        self.pages.addWidget(self._build_report())

        self.timer = QTimer(self)
        self.timer.setInterval(100)
        self.timer.timeout.connect(self._tick)
        self.flash = QTimer(self)
        self.flash.timeout.connect(self._flash_next_card)

    # ------------------------------------------------------------ pages
    def _build_intro(self) -> QWidget:
        intro = Panel(gold=True)
        intro.lay.addStretch(1)
        t = label("EXAMEN DE CROUPIER", "Title", align=Qt.AlignCenter)
        intro.lay.addWidget(t)
        txt = label(
            "25 questions tirées au sort, à traiter en 12 minutes :\n\n"
            "• calcul mental  • addition et soustraction de cartes  • tables de multiplication\n"
            "• paiements de la roulette  • paiements du blackjack  • composition de jetons\n"
            "• gestion de plusieurs joueurs\n\n"
            "Aucune correction pendant l'épreuve : le bilan détaillé s'affiche à la fin.\n"
            "Note sur 100 : moins de 50 = Insuffisant, 50 à 79 = En progression, "
            "80 et plus = Maîtrisé.", "Dim", wrap=True, align=Qt.AlignCenter)
        txt.setStyleSheet("font-size: 12pt;")
        intro.lay.addWidget(txt)
        intro.lay.addSpacing(16)
        go = button("Commencer l'examen", "Primary")
        go.setFixedWidth(300)
        go.setMinimumHeight(54)
        go.clicked.connect(self.start)
        intro.lay.addWidget(go, 0, Qt.AlignCenter)
        intro.lay.addStretch(2)
        return intro

    def _build_question_page(self) -> QWidget:
        qp = Panel(gold=True)
        top = QHBoxLayout()
        self.progress_lbl = label("", "Section")
        top.addWidget(self.progress_lbl)
        top.addStretch(1)
        self.cat_lbl = label("", "Dim")
        top.addWidget(self.cat_lbl)
        qp.lay.addLayout(top)
        self.global_bar = QProgressBar()
        self.global_bar.setObjectName("Countdown")
        self.global_bar.setRange(0, int(self.duration * 10))
        self.global_bar.setFixedHeight(8)
        qp.lay.addWidget(self.global_bar)
        self.prompt = label("", "Question", wrap=True, align=Qt.AlignCenter)
        self.prompt.setMinimumHeight(90)
        qp.lay.addWidget(self.prompt)
        self.content = QStackedWidget()
        self.content.addWidget(QWidget())                 # 0 : rien (question simple)
        self.card_view = CardWidget()
        self.content.addWidget(self.card_view)            # 1 : cartes
        self.pile = ChipPileWidget()
        self.content.addWidget(self.pile)                 # 2 : pile de jetons
        self.table = ChipTable(self.ctx.sound)
        self.content.addWidget(self.table)                # 3 : composition
        qp.lay.addWidget(self.content, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.answer = AnswerEdit()
        self.answer.returnPressed.connect(self.submit)
        row.addWidget(self.answer)
        self.ok_btn = button("Valider ⏎", "Primary")
        self.ok_btn.setMinimumHeight(58)
        self.ok_btn.clicked.connect(self.submit)
        row.addWidget(self.ok_btn)
        self.skip_btn = button("Passer", "Ghost")
        self.skip_btn.clicked.connect(self.skip)
        row.addWidget(self.skip_btn)
        row.addStretch(1)
        qp.lay.addLayout(row)
        return qp

    def _build_report(self) -> QWidget:
        rp = QWidget()
        rl = QHBoxLayout(rp)
        rl.setSpacing(16)
        left = Panel(gold=True)
        left.setFixedWidth(420)
        left.lay.addWidget(label("BILAN DE L'EXAMEN", "Section"))
        self.ring = ScoreRing()
        left.lay.addWidget(self.ring, 0, Qt.AlignCenter)
        self.verdict = label("", "Title", align=Qt.AlignCenter)
        left.lay.addWidget(self.verdict)
        grid = QHBoxLayout()
        self.r_time = StatTile("Temps total")
        self.r_ok = StatTile("Bonnes réponses")
        grid.addWidget(self.r_time)
        grid.addWidget(self.r_ok)
        left.lay.addLayout(grid)
        grid2 = QHBoxLayout()
        self.r_err = StatTile("Erreurs")
        self.r_avg = StatTile("Temps moyen")
        grid2.addWidget(self.r_err)
        grid2.addWidget(self.r_avg)
        left.lay.addLayout(grid2)
        self.r_xp = label("", "Dim", align=Qt.AlignCenter)
        left.lay.addWidget(self.r_xp)
        left.lay.addStretch(1)
        again = button("Repasser l'examen", "Primary")
        again.clicked.connect(self.start)
        left.lay.addWidget(again)
        rl.addWidget(left)
        right = Panel()
        right.lay.addWidget(label("POINTS FORTS", "Section"))
        self.strengths = label("", wrap=True)
        right.lay.addWidget(self.strengths)
        right.lay.addWidget(label("POINTS À AMÉLIORER", "Section"))
        self.weak = label("", wrap=True)
        right.lay.addWidget(self.weak)
        right.lay.addWidget(label("DÉTAIL DES QUESTIONS", "Section"))
        self.detail = QListWidget()
        self.detail.setWordWrap(True)
        right.lay.addWidget(self.detail, 1)
        rl.addWidget(right, 1)
        return rp

    # ------------------------------------------------------------------
    def _make_questions(self) -> list[Question]:
        return ex.build_exam(self.ctx.rules(), self.rng)

    def start(self) -> None:
        self.questions: list[Question] = self._make_questions()
        self.global_bar.setRange(0, int(self.duration * 10))
        self.records: list[ex.AnswerRecord] = []
        self.given: list[str | None] = []
        self.idx = 0
        self.t0 = time.perf_counter()
        self.running = True
        self.timer.start()
        self.pages.setCurrentIndex(1)
        self._show()

    def remaining(self) -> float:
        return self.duration - (time.perf_counter() - self.t0)

    def _tick(self) -> None:
        left = self.remaining()
        self.time_lbl.setText(fmt_time(max(0, left))[:5])
        self.global_bar.setValue(max(0, int(left * 10)))
        if left <= 0:
            self._finish()

    def _show(self) -> None:
        q = self.questions[self.idx]
        self.q_start = time.perf_counter()
        self.progress_lbl.setText(f"Question {self.idx + 1} / {len(self.questions)}")
        self.cat_lbl.setText(ex.CATEGORY_NAMES[q.category])
        self.prompt.setText(q.prompt)
        size = 28 if len(q.prompt) < 30 else (17 if len(q.prompt) < 110 else 14)
        self.prompt.setStyleSheet(f"font-size: {size}pt;")
        kind = q.extra.get("type", "number")
        self.answer.clear()
        self.answer.setVisible(kind != "chips")
        self.answer.setEnabled(True)
        self.ok_btn.setEnabled(True)
        if kind == "cards":
            self.content.setCurrentIndex(1)
            self.flash_cards = list(q.extra["cards"])
            self.card_view.pile = 0
            self.card_view.remaining = len(self.flash_cards)
            self.card_view.show_card(None, animate=False)
            self.answer.setEnabled(False)
            self.ok_btn.setEnabled(False)
            self.flash.start(1100)
            self._flash_next_card()
        elif kind == "stack":
            self.content.setCurrentIndex(2)
            self.pile.set_values(q.extra["stack"])
        elif kind == "chips":
            self.content.setCurrentIndex(3)
            self.table.clear()
            self.table.set_interactive(True)
        else:
            self.content.setCurrentIndex(0)
        if self.answer.isEnabled():
            self.answer.setFocus()

    def _flash_next_card(self) -> None:
        if not self.flash_cards:
            self.flash.stop()
            self.card_view.show_card(None, animate=False)
            self.answer.setEnabled(True)
            self.ok_btn.setEnabled(True)
            self.answer.setFocus()
            self.q_start = time.perf_counter()
            return
        card = self.flash_cards.pop(0)
        self.card_view.pile += 1 if self.card_view.card else 0
        self.card_view.remaining = len(self.flash_cards)
        self.card_view.show_card(card)
        self.ctx.sound.play("flip")

    def submit(self) -> None:
        if not self.running or not self.ok_btn.isEnabled():
            return
        q = self.questions[self.idx]
        if q.extra.get("type") == "chips":
            values = self.table.values()
            if not values:
                return
            ok = sum(values) == q.answer
            given = format_euros(sum(values))
        else:
            text = self.answer.text().strip()
            if not text:
                return
            ok = q.check(text)
            given = text
        self._record(ok, given)

    def skip(self) -> None:
        if self.running:
            self._record(False, None)

    def _record(self, ok: bool, given: str | None) -> None:
        q = self.questions[self.idx]
        self.flash.stop()
        self.records.append(ex.AnswerRecord(q.category, ok, time.perf_counter() - self.q_start))
        self.given.append(given)
        self.ctx.sound.play("chip")
        self.idx += 1
        if self.idx >= len(self.questions):
            self._finish()
        else:
            self._show()

    def _finish(self) -> None:
        if not self.running:
            return
        self.running = False
        self.timer.stop()
        self.flash.stop()
        self.table.set_interactive(False)
        total_time = min(self.duration, time.perf_counter() - self.t0)
        rep = ex.build_report(self.records, len(self.questions), total_time)
        self._on_report(rep)
        self.pages.setCurrentIndex(2)

    def _fill_detail(self, widget: QListWidget) -> None:
        """Liste corrigée des questions de l'épreuve."""
        widget.clear()
        for i, q in enumerate(self.questions):
            if i < len(self.records):
                ok = self.records[i].correct
                given = self.given[i] or "passée"
            else:
                ok, given = False, "temps écoulé"
            it = QListWidgetItem(
                f"{'✔' if ok else '✘'}  {i + 1}. [{ex.CATEGORY_NAMES[q.category]}] {q.prompt}\n"
                f"      Réponse : {q.answer_text()}" + ("" if ok else f"  —  vous : {given}") +
                ("" if ok else f"\n      {q.explanation}"))
            it.setForeground(QColor(COLORS["ok"] if ok else COLORS["ko"]))
            widget.addItem(it)

    def _on_report(self, rep: ex.ExamReport) -> None:
        color = VERDICT_COLORS[rep.verdict]
        self.ring.set_score(rep.score, color)
        self.verdict.setText(rep.verdict.upper())
        self.verdict.setStyleSheet(f"color: {color}; font-size: 22pt;")
        self.r_time.set_value(fmt_time(rep.total_time))
        self.r_ok.set_value(f"{rep.correct} / {len(self.questions)}")
        self.r_err.set_value(str(rep.errors + rep.unanswered))
        self.r_avg.set_value(f"{rep.avg_time:.1f} s".replace(".", ","))
        self.strengths.setText("\n".join("✔  " + s for s in rep.strengths) or "—")
        self.strengths.setStyleSheet(f"color: {COLORS['ok']};")
        self.weak.setText("\n".join("▲  " + s for s in rep.weaknesses) or "Rien à signaler.")
        self.weak.setStyleSheet(f"color: {COLORS['orange']};")
        self._fill_detail(self.detail)
        xp = self.ctx.record("exam", "examen", 1, rep.total_time, rep.correct,
                             rep.errors + rep.unanswered, rep.score >= 80, rep.correct,
                             ex.DURATION * 0.7,
                             {"score": rep.score, "verdict": rep.verdict,
                              "categories": {k: list(v) for k, v in rep.by_category.items()}})
        self.r_xp.setText(f"+{xp} XP")

    # ------------------------------------------------------------------
    def _go_back(self) -> None:
        self.on_leave()
        self.back.emit()

    def on_leave(self) -> None:
        self.running = False
        self.timer.stop()
        self.flash.stop()
        self.time_lbl.setText(fmt_time(self.duration)[:5])
        if self.pages.currentIndex() == 1:
            self.pages.setCurrentIndex(0)

    def demo(self, action: str) -> None:
        self.start()
        if action == "bilan":
            for q in self.questions:
                if self.rng.random() < 0.75:
                    self._record(True, q.answer_text())
                else:
                    self._record(False, "0")
