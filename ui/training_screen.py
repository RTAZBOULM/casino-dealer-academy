"""Écrans d'entraînement : calcul mental, tables de multiplication (et roulette),
exercices avec les cartes (fiche CCA)."""
from __future__ import annotations

import random
import time

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QColor, QKeySequence, QShortcut
from PySide6.QtWidgets import (QHBoxLayout, QHeaderView, QLineEdit, QListWidget,
                               QListWidgetItem, QProgressBar, QStackedWidget, QTableWidget,
                               QTableWidgetItem, QTabWidget, QVBoxLayout, QWidget)

from config import COLORS, parse_euros
from modules import card_training, mental_math, multiplication
from modules.questions import Question

from .theme import NUM_FONT, font
from .widgets import (CardWidget, Chronometer, Feedback, Panel, PerfTable, ScoreBadge,
                      ScreenHeader, Segmented, StatTile, button, fmt_time, label)


class AnswerEdit(QLineEdit):
    def __init__(self, placeholder: str = "Votre réponse", parent=None):
        super().__init__(parent)
        self.setPlaceholderText(placeholder)
        self.setAlignment(Qt.AlignCenter)
        self.setFixedWidth(320)
        self.setMinimumHeight(58)


# =========================================================================
#  Base des séries de questions
# =========================================================================
class QuizScreen(QWidget):
    """Série de questions chronométrée avec correction immédiate."""
    back = Signal()

    module_key = "mental"
    title = ""
    subtitle = ""
    levels: dict = {}

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.rng = random.Random()
        self.questions: list[Question] = []
        self.idx = 0
        self.correct = 0
        self.errors = 0
        self.streak = 0
        self.best_streak = 0
        self.q_start = 0.0
        self.running = False

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 4, 6, 4)
        root.setSpacing(14)
        self.header = ScreenHeader(self.title, self.subtitle)
        self.header.back.connect(self._go_back)
        self.chrono = Chronometer()
        self.score = ScoreBadge()
        self.header.right.addWidget(self.score)
        self.header.right.addWidget(self.chrono)
        root.addWidget(self.header)

        body = QHBoxLayout()
        body.setSpacing(16)
        root.addLayout(body, 1)

        # ---- Colonne de gauche : réglages
        left = Panel()
        left.setFixedWidth(300)
        left.lay.addWidget(label("NIVEAU", "Dim"))
        self.level_sel = QVBoxLayout()
        self.level_seg = Segmented([(k, v) for k, v in self.levels.items()])
        self.level_seg.layout().setDirection(QVBoxLayout.TopToBottom)
        left.lay.addWidget(self.level_seg)
        self.build_options(left.lay)
        left.lay.addStretch(1)
        self.start_btn = button("Commencer la série", "Primary")
        self.start_btn.setMinimumHeight(48)
        self.start_btn.clicked.connect(self.start)
        left.lay.addWidget(self.start_btn)
        body.addWidget(left)

        # ---- Centre : question
        center = Panel(gold=True)
        self.pages = QStackedWidget()
        center.lay.addWidget(self.pages)
        body.addWidget(center, 1)

        # Page 0 : accueil
        intro = QWidget()
        il = QVBoxLayout(intro)
        il.addStretch(1)
        self.intro_title = label(self.title, "Section", align=Qt.AlignCenter)
        self.intro_title.setStyleSheet("font-size: 20pt;")
        il.addWidget(self.intro_title)
        self.intro_text = label(self.intro(), "Dim", wrap=True, align=Qt.AlignCenter)
        il.addWidget(self.intro_text)
        il.addSpacing(10)
        go = button("Commencer  ▸", "Primary")
        go.setFixedWidth(240)
        go.setMinimumHeight(48)
        go.clicked.connect(self.start)
        il.addWidget(go, 0, Qt.AlignCenter)
        il.addStretch(2)
        self.pages.addWidget(intro)

        # Page 1 : question
        qpage = QWidget()
        ql = QVBoxLayout(qpage)
        ql.setSpacing(14)
        top = QHBoxLayout()
        self.progress_lbl = label("", "Dim")
        top.addWidget(self.progress_lbl)
        top.addStretch(1)
        self.limit_lbl = label("", "Dim")
        top.addWidget(self.limit_lbl)
        ql.addLayout(top)
        self.series_bar = QProgressBar()
        self.series_bar.setFixedHeight(8)
        ql.addWidget(self.series_bar)
        self.countdown = QProgressBar()
        self.countdown.setObjectName("Countdown")
        self.countdown.setFixedHeight(8)
        self.countdown.setRange(0, 1000)
        ql.addWidget(self.countdown)
        ql.addStretch(1)
        self.question_lbl = label("", "Question", wrap=True, align=Qt.AlignCenter)
        self.question_lbl.setMinimumHeight(140)
        ql.addWidget(self.question_lbl)
        ql.addSpacing(8)
        row = QHBoxLayout()
        row.addStretch(1)
        self.answer = AnswerEdit()
        self.answer.returnPressed.connect(self.validate)
        row.addWidget(self.answer)
        self.ok_btn = button("Valider ⏎", "Primary")
        self.ok_btn.setMinimumHeight(58)
        self.ok_btn.clicked.connect(self.validate)
        row.addWidget(self.ok_btn)
        row.addStretch(1)
        ql.addLayout(row)
        self.feedback = Feedback()
        ql.addWidget(self.feedback)
        ql.addStretch(2)
        self.pages.addWidget(qpage)

        # Page 2 : bilan
        res = QWidget()
        rl = QVBoxLayout(res)
        rl.addStretch(1)
        self.res_title = label("Série terminée", "Section", align=Qt.AlignCenter)
        self.res_title.setStyleSheet("font-size: 22pt;")
        rl.addWidget(self.res_title)
        self.res_score = label("", "Big", align=Qt.AlignCenter)
        self.res_score.setStyleSheet(f"font-size: 46pt; color: {COLORS['gold_light']};")
        rl.addWidget(self.res_score)
        tiles = QHBoxLayout()
        self.r_time = StatTile("Temps total")
        self.r_avg = StatTile("Temps moyen")
        self.r_streak = StatTile("Meilleure série")
        self.r_xp = StatTile("XP gagnée")
        for t in (self.r_time, self.r_avg, self.r_streak, self.r_xp):
            tiles.addWidget(t)
        rl.addLayout(tiles)
        self.res_msg = label("", "Dim", wrap=True, align=Qt.AlignCenter)
        rl.addWidget(self.res_msg)
        btns = QHBoxLayout()
        btns.addStretch(1)
        again = button("Rejouer", "Primary")
        again.clicked.connect(self.start)
        btns.addWidget(again)
        self.next_lvl = button("Niveau suivant ▸")
        self.next_lvl.clicked.connect(self._next_level)
        btns.addWidget(self.next_lvl)
        btns.addStretch(1)
        rl.addLayout(btns)
        rl.addStretch(2)
        self.pages.addWidget(res)

        # ---- Droite : historique
        right = Panel()
        right.setFixedWidth(330)
        self.build_right(right.lay)
        body.addWidget(right)

        self.q_timer = QTimer(self)
        self.q_timer.setInterval(50)
        self.q_timer.timeout.connect(self._tick_limit)
        self.score.set_score(0, 0)

    # ------------------------------------------------ à personnaliser
    def intro(self) -> str:
        return ""

    def build_options(self, lay) -> None:
        pass

    def build_right(self, lay) -> None:
        lay.addWidget(label("RÉPONSES DE LA SÉRIE", "Dim"))
        self.history = QListWidget()
        lay.addWidget(self.history, 1)

    def make_series(self, level: int) -> list[Question]:
        raise NotImplementedError

    def exercise_name(self, level: int) -> str:
        return f"niveau {level}"

    def target_time(self, n: int) -> float:
        return 6.0 * n

    # ------------------------------------------------------ déroulé
    def start(self) -> None:
        level = self.level_seg.value()
        self.level = level
        self.questions = self.make_series(level)
        self.idx = self.correct = self.errors = self.streak = self.best_streak = 0
        self.history.clear()
        self.series_bar.setRange(0, len(self.questions))
        self.chrono.reset()
        self.chrono.start()
        self.running = True
        self.level_seg.setEnabled(False)
        self.start_btn.setEnabled(False)
        self.pages.setCurrentIndex(1)
        self.feedback.show_message("", "info")
        self._show_question()

    def _show_question(self) -> None:
        q = self.questions[self.idx]
        self.progress_lbl.setText(f"Question {self.idx + 1} / {len(self.questions)}")
        self.series_bar.setValue(self.idx)
        self.question_lbl.setText(q.prompt)
        size = 44 if len(q.prompt) < 16 else (26 if len(q.prompt) < 30 else (18 if len(q.prompt) < 90 else 15))
        self.question_lbl.setStyleSheet(f"font-size: {size}pt;")
        self.answer.clear()
        self.answer.setEnabled(True)
        self.ok_btn.setEnabled(True)
        self.answer.setFocus()
        self.q_start = time.perf_counter()
        self.countdown.setVisible(bool(q.time_limit))
        self.limit_lbl.setText(f"Temps limite : {q.time_limit:.0f} s" if q.time_limit else "")
        if q.time_limit:
            self.countdown.setValue(1000)
            self.q_timer.start()

    def _tick_limit(self) -> None:
        q = self.questions[self.idx]
        left = q.time_limit - (time.perf_counter() - self.q_start)
        self.countdown.setValue(max(0, int(left / q.time_limit * 1000)))
        if left <= 0:
            self.q_timer.stop()
            self._judge(None, timeout=True)

    def validate(self) -> None:
        if not self.running or not self.answer.isEnabled():
            return
        text = self.answer.text().strip()
        if not text:
            return
        self._judge(text)

    def _judge(self, text: str | None, timeout: bool = False) -> None:
        self.q_timer.stop()
        q = self.questions[self.idx]
        ok = (text is not None) and q.check(text)
        self.answer.setEnabled(False)
        self.ok_btn.setEnabled(False)
        if ok:
            self.correct += 1
            self.streak += 1
            self.best_streak = max(self.best_streak, self.streak)
            self.feedback.show_message(f"✔  Exact !  {q.explanation}", "ok")
            self.ctx.sound.play("ok")
        else:
            self.errors += 1
            self.streak = 0
            given = "temps écoulé" if timeout else (text or "—")
            self.feedback.show_message(
                f"✘  {'Temps écoulé' if timeout else 'Erreur'} — réponse attendue : "
                f"{q.answer_text()}.  {q.explanation}", "ko")
            self.ctx.sound.play("error")
        item = QListWidgetItem(f"{'✔' if ok else '✘'}  {q.prompt[:60]}"
                               f"{'…' if len(q.prompt) > 60 else ''}\n      → {q.answer_text()}"
                               f"{'' if ok else f'  (vous : {given})'}")
        item.setForeground(QColor(COLORS["ok"] if ok else COLORS["ko"]))
        self.history.insertItem(0, item)
        self.score.set_score(self.correct, self.correct + self.errors)
        QTimer.singleShot(700 if ok else 2400, self._next)

    def _next(self) -> None:
        if not self.running:
            return
        self.idx += 1
        if self.idx >= len(self.questions):
            self._finish()
        else:
            self._show_question()

    def _finish(self) -> None:
        self.running = False
        duration = self.chrono.stop()
        n = len(self.questions)
        success = self.correct / n >= 0.8
        xp = self.ctx.record(self.module_key, self.exercise_name(self.level), self.level,
                             duration, self.correct, self.errors, success, self.best_streak,
                             self.target_time(n))
        self.series_bar.setValue(n)
        self.res_score.setText(f"{self.correct} / {n}")
        self.r_time.set_value(fmt_time(duration))
        self.r_avg.set_value(f"{duration / n:.1f} s".replace(".", ","))
        self.r_streak.set_value(str(self.best_streak))
        self.r_xp.set_value(f"+{xp}")
        if self.correct == n:
            msg = "Sans faute ! Passez au niveau suivant ou battez votre temps."
        elif success:
            msg = "Série réussie (80 % ou plus). Revoyez les erreurs dans la liste à droite."
        else:
            msg = "Série à retravailler : visez au moins 8 bonnes réponses sur 10."
        self.res_msg.setText(msg)
        self.res_title.setText("Série réussie" if success else "Série terminée")
        self.next_lvl.setVisible(self.level < max(self.levels))
        self.pages.setCurrentIndex(2)
        self.level_seg.setEnabled(True)
        self.start_btn.setEnabled(True)

    def _next_level(self) -> None:
        self.level_seg.set_value(min(max(self.levels), self.level + 1))
        self.start()

    def _go_back(self) -> None:
        self.on_leave()
        self.back.emit()

    def on_leave(self) -> None:
        self.running = False
        self.q_timer.stop()
        self.chrono.reset()
        self.level_seg.setEnabled(True)
        self.start_btn.setEnabled(True)
        self.pages.setCurrentIndex(0)

    def demo(self, action: str) -> None:  # utilisé par l'outil de capture
        self.start()


# =========================================================================
#  Calcul mental
# =========================================================================
class MentalMathScreen(QuizScreen):
    module_key = "mental"
    title = "Calcul mental"
    subtitle = "Rapidité et exactitude : la base du métier"
    levels = mental_math.LEVELS

    def intro(self) -> str:
        return ("Séries de 10 calculs chronométrés : additions de mises, rendus de monnaie,\n"
                "demi-euros et paiements du blackjack. Saisissez la réponse puis Entrée.\n"
                "Les montants s'écrivent avec une virgule : 22,50.")

    def make_series(self, level):
        return mental_math.series(level, self.rng)

    def target_time(self, n):
        return {1: 5, 2: 7, 3: 9, 4: 12}.get(self.level, 8) * n


# =========================================================================
#  Tables de multiplication
# =========================================================================
class MultiplicationScreen(QuizScreen):
    module_key = "multiplication"
    title = "Tables de multiplication"
    subtitle = "x5, x8, x11, x17, x35 — les paiements de la roulette"
    levels = {k: v[0] for k, v in multiplication.LEVELS.items()}

    def __init__(self, ctx, parent=None):
        super().__init__(ctx, parent)
        self.mode_seg.changed.connect(self._mode_changed)

    def intro(self) -> str:
        return ("Mode tables : « 17 × 8 = ? », le plus vite possible.\n"
                "Mode roulette : calculez le gain d'un joueur (plein 35:1, cheval 17:1,\n"
                "transversale 11:1, carré 8:1, sixain 5:1). Le tableau de référence est à droite.")

    def build_options(self, lay) -> None:
        lay.addSpacing(10)
        lay.addWidget(label("MODE", "Dim"))
        self.mode_seg = Segmented([("tables", "Tables"), ("roulette", "Roulette")])
        lay.addWidget(self.mode_seg)

    def _mode_changed(self, mode) -> None:
        if mode == "roulette":
            opts = multiplication.ROULETTE_LEVELS
        else:
            opts = {k: v[0] for k, v in multiplication.LEVELS.items()}
        for k, b in self.level_seg.buttons.items():
            b.setVisible(k in opts)
            if k in opts:
                b.setText(opts[k])
        if self.level_seg.value() not in opts:
            self.level_seg.set_value(1)
        self.levels = opts

    def build_right(self, lay) -> None:
        tabs = QTabWidget()
        hist = QWidget()
        hl = QVBoxLayout(hist)
        hl.setContentsMargins(6, 8, 6, 6)
        self.history = QListWidget()
        hl.addWidget(self.history)
        tabs.addTab(hist, "Réponses")
        tabs.addTab(self._reference_table(), "Tableau de référence")
        lay.addWidget(tabs, 1)

    def _reference_table(self) -> QTableWidget:
        t = multiplication.table()
        tw = QTableWidget(20, len(multiplication.MULTIPLIERS))
        tw.setHorizontalHeaderLabels([f"x {m}" for m in multiplication.MULTIPLIERS])
        tw.setVerticalHeaderLabels([f"x {f}" for f in multiplication.FACTORS])
        tw.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        tw.verticalHeader().setDefaultSectionSize(24)
        tw.setEditTriggers(QTableWidget.NoEditTriggers)
        tw.setAlternatingRowColors(True)
        tw.verticalHeader().setStyleSheet(f"color: {COLORS['gold_light']};")
        for c, m in enumerate(multiplication.MULTIPLIERS):
            for r, v in enumerate(t[m]):
                it = QTableWidgetItem(str(v))
                it.setTextAlignment(Qt.AlignCenter)
                it.setFont(font(NUM_FONT, 10, True))
                tw.setItem(r, c, it)
        return tw

    def make_series(self, level):
        roulette = self.mode_seg.value() == "roulette"
        return multiplication.series(level, roulette, self.rng,
                                     10 if roulette else multiplication.SERIES_LENGTH)

    def exercise_name(self, level):
        mode = self.mode_seg.value()
        return f"{mode} {level}"

    def target_time(self, n):
        return (10 if self.mode_seg.value() == "roulette" else 4) * n


# =========================================================================
#  Exercices avec les cartes (fiche CCA)
# =========================================================================
class CardTrainingScreen(QWidget):
    back = Signal()

    TARGETS = {"ex1": 120, "ex2": 120, "ex3": 240}

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        self.rng = random.Random()
        self.ex: card_training.CardExercise | None = None

        root = QVBoxLayout(self)
        root.setContentsMargins(6, 4, 6, 4)
        root.setSpacing(14)
        header = ScreenHeader("Exercices avec les cartes",
                              "Jeu de 52 cartes sans les 10 ni les figures : 36 cartes, total 180")
        header.back.connect(self._go_back)
        self.chrono = Chronometer()
        header.right.addWidget(self.chrono)
        root.addWidget(header)
        body = QHBoxLayout()
        body.setSpacing(16)
        root.addLayout(body, 1)

        # ---- Gauche
        left = Panel()
        left.setFixedWidth(310)
        left.lay.addWidget(label("EXERCICE", "Dim"))
        self.ex_seg = Segmented(list(card_training.EXERCISES.items()))
        self.ex_seg.layout().setDirection(QVBoxLayout.TopToBottom)
        self.ex_seg.changed.connect(lambda _: self._load_table())
        left.lay.addWidget(self.ex_seg)
        left.lay.addSpacing(8)
        left.lay.addWidget(label("CONTRÔLE", "Dim"))
        self.mode_seg = Segmented([("chaque", "À chaque carte"), ("surprise", "Surprise")])
        left.lay.addWidget(self.mode_seg)
        rules = label(
            "Partez de 0 et additionnez les cartes une par une jusqu'à 180 (exercice 1), "
            "ou partez de 180 et déduisez-les jusqu'à 0 (exercice 2). L'exercice 3 enchaîne "
            "les deux.\n\nUne erreur en chemin : recommencez !\n\n"
            "Mode surprise : passez les cartes avec Espace ; le total vous est demandé à "
            "des moments imprévus.\n\nDémarrez lentement : la vitesse s'acquiert au fur et "
            "à mesure.", "Dim", wrap=True)
        rules.setStyleSheet("font-size: 9.5pt;")
        left.lay.addWidget(rules)
        left.lay.addStretch(1)
        self.start_btn = button("Commencer l'essai", "Primary")
        self.start_btn.setMinimumHeight(48)
        self.start_btn.clicked.connect(self.start)
        left.lay.addWidget(self.start_btn)
        body.addWidget(left)

        # ---- Centre
        center = Panel(gold=True)
        top = QHBoxLayout()
        self.status = label("Choisissez un exercice puis « Commencer l'essai ».", "Instruction")
        top.addWidget(self.status)
        top.addStretch(1)
        self.total_hint = label("", "Dim")
        top.addWidget(self.total_hint)
        center.lay.addLayout(top)
        self.card_view = CardWidget()
        center.lay.addWidget(self.card_view, 1)
        row = QHBoxLayout()
        row.addStretch(1)
        self.answer = AnswerEdit("Total")
        self.answer.returnPressed.connect(self.validate)
        self.answer.setEnabled(False)
        row.addWidget(self.answer)
        self.ok_btn = button("Valider ⏎", "Primary")
        self.ok_btn.setMinimumHeight(58)
        self.ok_btn.clicked.connect(self.validate)
        self.ok_btn.setEnabled(False)
        row.addWidget(self.ok_btn)
        self.next_btn = button("Carte suivante  ␣", "Orange")
        self.next_btn.setMinimumHeight(58)
        self.next_btn.clicked.connect(self.next_card)
        self.next_btn.setVisible(False)
        row.addWidget(self.next_btn)
        row.addStretch(1)
        center.lay.addLayout(row)
        self.feedback = Feedback()
        center.lay.addWidget(self.feedback)
        body.addWidget(center, 1)
        self.space = QShortcut(QKeySequence(Qt.Key_Space), self)
        self.space.activated.connect(self.next_card)

        # ---- Droite
        right = Panel()
        right.setFixedWidth(300)
        right.lay.addWidget(label("TABLEAU DES ESSAIS", "Section"))
        self.table_title = label("", "Dim")
        right.lay.addWidget(self.table_title)
        self.table = PerfTable()
        right.lay.addWidget(self.table, 1)
        self.best_lbl = label("", "Dim")
        right.lay.addWidget(self.best_lbl)
        body.addWidget(right)
        self._load_table()

    # ------------------------------------------------------------------
    def on_enter(self) -> None:
        self._load_table()

    def _load_table(self) -> None:
        ex = self.ex_seg.value()
        rows = self.ctx.db.attempts("cards", ex, newest_first=False)
        self.table.load(rows)
        self.table_title.setText(card_training.EXERCISES[ex])
        ok = [r["duration"] for r in rows if r["success"]]
        if not rows:
            self.best_lbl.setText("Aucun essai.")
        else:
            best = fmt_time(min(ok)) if ok else "—"
            self.best_lbl.setText(f"Meilleur temps : {best}  ·  {len(ok)} réussi(s) sur {len(rows)}")

    def start(self) -> None:
        ex, mode = self.ex_seg.value(), self.mode_seg.value()
        self.ex = card_training.CardExercise(ex, mode, self.rng)
        self.correct_inputs = 0
        self.chrono.reset()
        self.chrono.start()
        self.start_btn.setText("Recommencer")
        self.feedback.show_message("", "info")
        start = self.ex.start_total
        self.status.setText(f"Départ : {start}.  " +
                            ("Additionnez !" if ex != "ex2" else "Soustrayez !"))
        self._show_current()

    def _show_current(self) -> None:
        step = self.ex.current
        self.card_view.pile = self.ex.index
        self.card_view.remaining = self.ex.cards_total - self.ex.index - 1
        self.card_view.show_card(step.card)
        self.ctx.sound.play("flip")
        surprise = self.ex.mode == "surprise"
        self.total_hint.setText(f"Carte {self.ex.index + 1} / {self.ex.cards_total}")
        if surprise and not step.checkpoint:
            self.answer.setEnabled(False)
            self.ok_btn.setEnabled(False)
            self.next_btn.setVisible(True)
            self.next_btn.setEnabled(True)
            self.setFocus()
        else:
            self.next_btn.setVisible(surprise)
            self.next_btn.setEnabled(False)
            self.answer.setEnabled(True)
            self.ok_btn.setEnabled(True)
            self.answer.clear()
            self.answer.setFocus()
            if surprise:
                self.feedback.show_message("CONTRÔLE ! Annoncez le total après cette carte.", "warn")

    def next_card(self) -> None:
        if not self.ex or self.ex.finished or not self.next_btn.isVisibleTo(self) \
                or not self.next_btn.isEnabled():
            return
        self.ex.advance()
        self._show_current()

    def validate(self) -> None:
        if not self.ex or self.ex.finished or not self.answer.isEnabled():
            return
        text = self.answer.text().strip()
        if not text:
            return
        value = parse_euros(text)
        res = self.ex.submit(None if value is None or value % 100 else value // 100)
        if res.correct:
            self.correct_inputs += 1
            if self.ex.finished:
                self._finish()
                return
            if self.ex.exercise == "ex3" and self.ex.index == 36:
                self.feedback.show_message("180 atteint ! Enchaînez : soustrayez jusqu'à 0.", "ok")
                self.ctx.sound.play("ok")
                self.status.setText("Deuxième phase : de 180 à 0.")
            elif self.ex.mode == "surprise":
                self.feedback.show_message("✔  Exact, continuez.", "ok")
            self._show_current()
        else:
            self.ctx.sound.play("error")
            self._finish(res.explanation)

    def _finish(self, error: str | None = None) -> None:
        duration = self.chrono.stop()
        ok = error is None
        self.answer.setEnabled(False)
        self.ok_btn.setEnabled(False)
        self.next_btn.setVisible(False)
        target = self.TARGETS[self.ex.exercise] * (0.8 if self.ex.mode == "surprise" else 1)
        xp = self.ctx.record("cards", self.ex.exercise, 1 if self.ex.mode == "chaque" else 2,
                             duration, self.correct_inputs, 0 if ok else 1, ok,
                             self.correct_inputs, target,
                             {"mode": self.ex.mode, "cards": self.ex.index})
        if ok:
            self.ctx.sound.play("levelup")
            end = self.ex.steps[-1].after
            self.status.setText(f"OK — {end} atteint en {fmt_time(duration)}")
            self.feedback.show_message(f"✔  Bravo ! Exercice réussi en {fmt_time(duration)}. "
                                       f"+{xp} XP", "ok")
        else:
            self.status.setText(f"KO — carte {self.ex.index + 1} / {self.ex.cards_total}")
            self.feedback.show_message(f"✘  {error}  (+{xp} XP)", "ko")
        self._load_table()

    def _go_back(self) -> None:
        self.on_leave()
        self.back.emit()

    def on_leave(self) -> None:
        if self.ex and not self.ex.finished:
            self.ex = None
        self.chrono.reset()
        self.answer.setEnabled(False)
        self.ok_btn.setEnabled(False)
        self.next_btn.setVisible(False)
        self.card_view.show_card(None, animate=False)
        self.card_view.pile = self.card_view.remaining = 0
        self.status.setText("Choisissez un exercice puis « Commencer l'essai ».")
        self.feedback.show_message("", "info")

    def demo(self, action: str) -> None:
        self.start()
        for _ in range(5):
            self.answer.setText(str(self.ex.current.after))
            self.validate()
