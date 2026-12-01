"""Partie classée : 12 questions chronométrées qui font gagner ou perdre des points de rang."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, Qt
from PySide6.QtWidgets import (QGridLayout, QHBoxLayout, QListWidget, QMessageBox, QProgressBar,
                               QVBoxLayout, QWidget)

from config import COLORS
from modules import exam as ex
from modules import ranked as rk
from modules.questions import Question

from .exam_screen import ExamScreen, ScoreRing
from .rank_badge import RankBadge, RankLadder
from .widgets import Panel, StatTile, button, fmt_time, label

RULES_TEXT = (
    f"{rk.RANKED_QUESTIONS} questions mélangées et chronométrées. "
    f"Victoire à partir de {rk.WIN_SCORE} % de bonnes réponses.\n\n"
    "•  Victoire : +20 à +36 PR (bonus de série de victoires)\n"
    "•  Défaite : −15 à −30 PR\n"
    f"•  Les {rk.PLACEMENT_MATCHES} premières parties servent au placement\n"
    f"•  Après une montée de rang : {rk.SHIELD_MATCHES} parties de protection\n"
    "•  Plus le rang est haut, plus les questions sont dures et le temps court\n"
    "•  Abandonner une partie compte comme une défaite"
)


def _bar(height: int = 14) -> QProgressBar:
    b = QProgressBar()
    b.setRange(0, 1000)
    b.setTextVisible(False)
    b.setFixedHeight(height)
    return b


class RankedScreen(ExamScreen):
    screen_title = "Partie classée"
    screen_subtitle = "Gagnez des points de rang, montez de Cuivre à Champion"

    def __init__(self, ctx, parent=None):
        self.band = rk.BANDS[1]
        self.last_result: rk.MatchResult | None = None
        super().__init__(ctx, parent)
        self.refresh_intro()

    # ------------------------------------------------------------ pages
    def _build_intro(self) -> QWidget:
        page = Panel(gold=True)
        top = QHBoxLayout()
        top.setSpacing(28)
        left = QVBoxLayout()
        left.setSpacing(10)
        left.addStretch(1)
        self.i_badge = RankBadge(210)
        left.addWidget(self.i_badge, 0, Qt.AlignCenter)
        self.i_rank = label("", "Title", align=Qt.AlignCenter)
        self.i_rank.setStyleSheet("font-size: 26pt;")
        left.addWidget(self.i_rank)
        self.i_bar = _bar()
        left.addWidget(self.i_bar)
        self.i_rp = label("", "Dim", align=Qt.AlignCenter)
        left.addWidget(self.i_rp)
        left.addStretch(1)
        top.addLayout(left, 2)

        right = QVBoxLayout()
        right.setSpacing(10)
        tiles = QGridLayout()
        tiles.setSpacing(8)
        self.i_matches = StatTile("Parties")
        self.i_rate = StatTile("Victoires")
        self.i_streak = StatTile("Série en cours")
        self.i_best = StatTile("Meilleur rang")
        for i, t in enumerate([self.i_matches, self.i_rate, self.i_streak, self.i_best]):
            tiles.addWidget(t, i // 2, i % 2)
        right.addLayout(tiles)
        rules = label(RULES_TEXT, wrap=True)
        rules.setStyleSheet(f"color: {COLORS['text']}; font-size: 11pt;")
        right.addWidget(rules)
        self.i_band = label("", "Section")
        right.addWidget(self.i_band)
        self.i_shield = label("", "Dim")
        right.addWidget(self.i_shield)
        right.addStretch(1)
        go = button("Lancer une partie classée", "Primary")
        go.setMinimumHeight(56)
        go.clicked.connect(self.start)
        right.addWidget(go)
        top.addLayout(right, 3)
        page.lay.addLayout(top, 1)
        page.lay.addWidget(label("ÉCHELLE DES RANGS", "Dim"))
        self.ladder = RankLadder()
        page.lay.addWidget(self.ladder)
        return page

    def _build_report(self) -> QWidget:
        page = QWidget()
        lay = QHBoxLayout(page)
        lay.setSpacing(16)
        left = Panel(gold=True)
        left.setFixedWidth(440)
        self.r_outcome = label("", "Title", align=Qt.AlignCenter)
        left.lay.addWidget(self.r_outcome)
        self.r_delta = label("", "Big", align=Qt.AlignCenter)
        left.lay.addWidget(self.r_delta)
        self.r_badge = RankBadge(170)
        left.lay.addWidget(self.r_badge, 0, Qt.AlignCenter)
        self.r_rank = label("", "Section", align=Qt.AlignCenter)
        self.r_rank.setStyleSheet("font-size: 20pt;")
        left.lay.addWidget(self.r_rank)
        self.r_bar = _bar()
        left.lay.addWidget(self.r_bar)
        self.r_rp = label("", "Dim", align=Qt.AlignCenter, wrap=True)
        left.lay.addWidget(self.r_rp)
        self.r_xp = label("", "Dim", align=Qt.AlignCenter)
        left.lay.addWidget(self.r_xp)
        left.lay.addStretch(1)
        again = button("Rejouer une partie classée", "Primary")
        again.setMinimumHeight(50)
        again.clicked.connect(self.start)
        left.lay.addWidget(again)
        home = button("Retour à l'accueil classé", "Ghost")
        home.clicked.connect(self._to_intro)
        left.lay.addWidget(home)
        lay.addWidget(left)

        right = Panel()
        row = QHBoxLayout()
        self.ring = ScoreRing()
        row.addWidget(self.ring)
        col = QVBoxLayout()
        self.r_ok = StatTile("Bonnes réponses")
        self.r_time = StatTile("Temps")
        self.r_level = StatTile("Difficulté")
        for t in (self.r_ok, self.r_time, self.r_level):
            col.addWidget(t)
        row.addLayout(col, 1)
        right.lay.addLayout(row)
        right.lay.addWidget(label("DÉTAIL DES QUESTIONS", "Section"))
        self.detail = QListWidget()
        self.detail.setWordWrap(True)
        right.lay.addWidget(self.detail, 1)
        lay.addWidget(right, 1)
        self.bar_anim = QPropertyAnimation(self.r_bar, b"value", self)
        self.bar_anim.setDuration(1400)
        self.bar_anim.setEasingCurve(QEasingCurve.OutCubic)
        return page

    # ----------------------------------------------------------- accueil
    def refresh_intro(self) -> None:
        st = self.ctx.ranked_state()
        self.band = rk.band_for(st.rp, st.placed)
        self.duration = self.band.duration
        if not self.running:
            self.time_lbl.setText(fmt_time(self.duration)[:5])
        rank = st.rank
        self.i_badge.set_rank(rank)
        self.ladder.set_current(rank.tier if rank else -1)
        if rank is None:
            self.i_rank.setText("Non classé")
            done = len(st.placement)
            self.i_bar.setValue(int(done / rk.PLACEMENT_MATCHES * 1000))
            self.i_rp.setText(f"Placement : {done} / {rk.PLACEMENT_MATCHES} parties jouées")
        else:
            self.i_rank.setText(rank.label)
            self.i_rank.setStyleSheet(f"font-size: 26pt; color: {rank.color};")
            self.i_bar.setValue(int(rank.progress * 1000))
            if rank.next_floor is None:
                self.i_rp.setText(f"{st.rp} PR · rang maximal")
            else:
                self.i_rp.setText(f"{st.rp - rank.floor} / {rk.DIVISION_RP} PR vers "
                                  f"{rank.next_label}  ·  {st.rp} PR au total")
        self.i_matches.set_value(str(st.matches))
        self.i_rate.set_value(f"{st.win_rate:.0f} %" if st.matches else "—")
        self.i_streak.set_value(str(st.streak))
        self.i_best.set_value(st.best_rank.label if st.best_rank else "—")
        self.i_band.setText(f"Difficulté : {self.band.name}  ·  {rk.RANKED_QUESTIONS} questions "
                            f"en {fmt_time(self.band.duration)[:5]}")
        self.i_shield.setText(f"Protection de rang active : {st.shield} partie(s)"
                              if st.shield else "")

    def _to_intro(self) -> None:
        self.refresh_intro()
        self.pages.setCurrentIndex(0)

    def on_enter(self) -> None:
        if not self.running and self.pages.currentIndex() != 2:
            self._to_intro()

    # ------------------------------------------------------------ partie
    def _make_questions(self) -> list[Question]:
        st = self.ctx.ranked_state()
        self.band = rk.band_for(st.rp, st.placed)
        self.duration = self.band.duration
        return ex.build_exam(self.ctx.rules(), self.rng, rk.RANKED_PLAN, self.band.levels)

    def _on_report(self, rep: ex.ExamReport) -> None:
        res, xp = self.ctx.record_ranked(
            rep.score, rep.total_time, rep.correct, rep.errors + rep.unanswered,
            {"band": self.band.name,
             "categories": {k: list(v) for k, v in rep.by_category.items()}})
        self.last_result = res
        ok_col, ko_col = COLORS["ok"], COLORS["ko"]
        self.r_outcome.setText("VICTOIRE" if res.won else "DÉFAITE")
        self.r_outcome.setStyleSheet(f"font-size: 30pt; letter-spacing: 6px;"
                                     f"color: {ok_col if res.won else ko_col};")
        st = self.ctx.ranked_state()
        rank = res.new_rank
        if not st.placed:
            self.r_delta.setText(f"Placement {res.placement_count} / {rk.PLACEMENT_MATCHES}")
            self.r_delta.setStyleSheet(f"font-size: 20pt; color: {COLORS['gold_light']};")
            self.r_rank.setText("Non classé")
            self.r_rank.setStyleSheet("font-size: 20pt;")
            self.r_rp.setText(f"Encore {rk.PLACEMENT_MATCHES - res.placement_count} partie(s) "
                              "avant de connaître votre rang.")
            start, end = (res.placement_count - 1) * 200, res.placement_count * 200
        elif res.placement_done:
            self.r_delta.setText("Placement terminé")
            self.r_delta.setStyleSheet(f"font-size: 20pt; color: {COLORS['gold_light']};")
            self.r_rp.setText(f"Score moyen de placement : "
                              f"{sum(st.placement) / len(st.placement):.0f} / 100 · {st.rp} PR")
            start, end = 0, int(rank.progress * 1000)
        else:
            sign = "+" if res.delta >= 0 else "−"
            self.r_delta.setText(f"{sign}{abs(res.delta)} PR")
            self.r_delta.setStyleSheet(f"font-size: 34pt; font-weight: bold;"
                                       f"color: {ok_col if res.delta >= 0 else ko_col};")
            end = int(rank.progress * 1000)
            if res.promoted:
                start = 0
            elif res.demoted:
                start = 1000
            else:
                start = int(res.old_rank.progress * 1000)
            extra = []
            if res.promoted:
                extra.append(f"Promotion : {res.old_rank.label} → {rank.label}")
            if res.demoted:
                extra.append(f"Rétrogradation : {res.old_rank.label} → {rank.label}")
            if res.shielded:
                extra.append("La protection de rang vous a évité de descendre.")
            if rank.next_floor is not None:
                extra.append(f"{st.rp - rank.floor} / {rk.DIVISION_RP} PR vers {rank.next_label}")
            else:
                extra.append(f"{st.rp} PR · rang maximal")
            self.r_rp.setText("\n".join(extra))
        if rank is not None:
            self.r_rank.setText(rank.label)
            self.r_rank.setStyleSheet(f"font-size: 20pt; color: {rank.color};")
        self.r_badge.set_rank(rank)
        self.bar_anim.stop()
        self.r_bar.setValue(start)
        self.bar_anim.setStartValue(start)
        self.bar_anim.setEndValue(end)
        self.bar_anim.start()
        self.r_xp.setText(f"Score {rep.score} / 100  ·  +{xp} XP")
        self.ring.set_score(rep.score, ok_col if res.won else ko_col)
        self.r_ok.set_value(f"{rep.correct} / {len(self.questions)}")
        self.r_time.set_value(fmt_time(rep.total_time))
        self.r_level.set_value(self.band.name)
        self._fill_detail(self.detail)

    # ----------------------------------------------------------- abandon
    def _go_back(self) -> None:
        if self.running:
            ans = QMessageBox.question(
                self, "Abandonner la partie ?",
                "Quitter maintenant compte comme une défaite en classé.\n"
                "Voulez-vous vraiment abandonner ?")
            if ans != QMessageBox.Yes:
                return
            self._finish()
            return
        super()._go_back()

    def on_leave(self) -> None:
        if self.running:          # fermeture ou changement d'écran : abandon
            self._finish()
        self.bar_anim.stop()
        super().on_leave()

    # ------------------------------------------------------------- démo
    def demo(self, action: str) -> None:
        if action == "accueil":
            self._to_intro()
            return
        self.start()
        for q in list(self.questions):
            ok = action == "victoire" or self.rng.random() < 0.3
            self._record(ok, q.answer_text() if ok else "0")
