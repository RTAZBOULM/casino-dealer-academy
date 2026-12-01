"""Tests d'interface : on pilote les écrans comme le ferait un apprenti.

Ils tournent sans fenêtre visible (plateforme Qt « offscreen »).
"""
import os
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from database import Database  # noqa: E402
from modules import blackjack as bj  # noqa: E402
from modules import chip_training as ct  # noqa: E402


@pytest.fixture(scope="module")
def app():
    a = QApplication.instance() or QApplication([])
    yield a


@pytest.fixture
def ctx(app):
    from ui.context import AppContext
    c = AppContext(Database(":memory:"))
    c.sound.enabled = False
    c.settings["animation_speed"] = 0.05
    return c


def pump(app, ms=20):
    end = time.perf_counter() + ms / 1000
    while time.perf_counter() < end:
        app.processEvents()


def play_round(app, screen, mistakes: bool = False, max_steps: int = 600) -> None:
    """Joue un coup entier en donnant les bonnes réponses (ou des erreurs)."""
    screen.new_round()
    for _ in range(max_steps):
        pump(app, 15)
        if screen.queue.running:
            continue
        st = screen.state
        if st == "done":
            return
        if st in ("deal", "player_action", "collect_bust"):
            screen._main_action()
        elif st == "announce":
            t = screen._announce_target
            hand = screen.round.dealer if t[0] == "dealer" else screen.round.hand_at(t[1], t[2])
            text = "bj" if hand.is_blackjack else str(hand.total)
            screen.answer.setText("99" if mistakes else text)
            screen._submit_announcement()
            pump(app, 60)
        elif st == "dealer_decide":
            must = bj.dealer_should_hit(screen.round.dealer, screen.ctx.rules())
            screen._dealer_choice(must != mistakes)
        elif st == "settle":
            s, h = screen.settle_list[0]
            out = screen.round.outcome(s, h)
            choice = out.action
            if mistakes:
                choice = "egalite" if out.action != "egalite" else "payer"
            screen._settle_choice(choice)
        elif st == "pay":
            if not mistakes:
                for v, k in ct.optimal_composition(screen.pay_outcome.gain).items():
                    for _ in range(k):
                        screen._rack_pick(v)
            screen._validate_payment()
            pump(app, 80)
    raise AssertionError(f"Coup bloqué dans l'état {screen.state}")


@pytest.mark.parametrize("level", [1, 2, 3])
def test_blackjack_rounds_without_error(app, ctx, level):
    from ui.blackjack_table import BlackjackScreen
    screen = BlackjackScreen(ctx)
    screen.level_seg.set_value(level)
    for _ in range(4):
        play_round(app, screen)
        assert screen.errors == 0, [screen.journal.item(i).text() for i in range(screen.journal.count())]
    rows = ctx.db.attempts("blackjack")
    assert len(rows) == 4 and all(r["success"] for r in rows)


def test_blackjack_american_rules(app, ctx):
    from ui.blackjack_table import BlackjackScreen
    ctx.db.set("rules", {"european": False, "dealer_hits_soft17": True, "blackjack_payout": "6:5"})
    screen = BlackjackScreen(ctx)
    screen.level_seg.set_value(3)
    for _ in range(4):
        play_round(app, screen)
        assert screen.errors == 0


def test_blackjack_mistakes_are_counted(app, ctx):
    from ui.blackjack_table import BlackjackScreen
    screen = BlackjackScreen(ctx)
    play_round(app, screen, mistakes=True)
    assert screen.errors > 0
    assert not ctx.db.attempts("blackjack")[0]["success"]


def test_blackjack_situations(app, ctx):
    from ui.blackjack_table import BlackjackScreen
    screen = BlackjackScreen(ctx)
    screen.mode_seg.set_value("situations")
    for level in (1, 2, 3):
        screen.level_seg.set_value(level)
        play_round(app, screen)
        assert screen.errors == 0


def test_card_training_screen(app, ctx):
    from ui.training_screen import CardTrainingScreen
    screen = CardTrainingScreen(ctx)
    screen.start()
    while not screen.ex.finished:
        screen.answer.setText(str(screen.ex.current.after))
        screen.validate()
    assert screen.ex.success
    assert ctx.db.attempts("cards")[0]["success"]


def test_quiz_screens(app, ctx):
    from ui.training_screen import MentalMathScreen, MultiplicationScreen
    for cls in (MentalMathScreen, MultiplicationScreen):
        screen = cls(ctx)
        screen.start()
        for _ in range(len(screen.questions)):
            q = screen.questions[screen.idx]
            screen.answer.setText(q.answer_text().replace(" €", ""))
            screen.validate()
            pump(app, 5)
            screen._next()
        assert screen.correct == len(screen.questions)


def answer_all(screen, right=True):
    """Répond à toutes les questions d'une épreuve (justes ou fausses)."""
    while screen.running:
        q = screen.questions[screen.idx]
        kind = q.extra.get("type")
        if kind == "cards":
            while not screen.ok_btn.isEnabled():
                screen._flash_next_card()
        if kind == "chips":
            screen.table.clear()
            comp = ct.optimal_composition(q.answer if right else q.answer + 50)
            for v, k in comp.items():
                for _ in range(k):
                    screen.table.add_chip(v)
        else:
            screen.answer.setText(q.answer_text().replace(" €", "") if right else "99999")
        screen.submit()


def test_exam_full_pass(app, ctx):
    from ui.exam_screen import ExamScreen
    screen = ExamScreen(ctx)
    screen.start()
    while screen.running:
        q = screen.questions[screen.idx]
        kind = q.extra.get("type")
        if kind == "cards":
            while not screen.ok_btn.isEnabled():
                screen._flash_next_card()
        if kind == "chips":
            for v, k in ct.optimal_composition(q.answer).items():
                for _ in range(k):
                    screen.table.add_chip(v)
        else:
            screen.answer.setText(q.answer_text().replace(" €", ""))
        screen.submit()
    rows = ctx.db.attempts("exam")
    assert rows[0]["details"]["score"] == 100 and rows[0]["details"]["verdict"] == "Maîtrisé"


def test_all_screens_open(app, ctx):
    from ui.main_window import MainWindow
    win = MainWindow(ctx)
    for key in ["mental", "blackjack", "chips", "multiplication", "cards", "exam", "ranked",
                "stats", "settings", "menu"]:
        win.show_screen(key)
        pump(app, 10)


def test_ranked_placement_then_win_and_loss(app, ctx):
    from modules import ranked as rk
    from ui.ranked_screen import RankedScreen
    screen = RankedScreen(ctx)
    assert screen.i_rank.text() == "Non classé"
    for _ in range(rk.PLACEMENT_MATCHES):
        screen.start()
        assert len(screen.questions) == rk.RANKED_QUESTIONS
        answer_all(screen, right=True)
    st = ctx.ranked_state()
    assert st.placed and st.rp == rk.PLACEMENT_CAP
    assert screen.last_result.placement_done
    # Victoire : les PR montent, la partie est enregistrée
    screen.start()
    assert screen.duration == rk.BANDS[2].duration      # Platine : difficile
    answer_all(screen, right=True)
    st = ctx.ranked_state()
    assert screen.last_result.won and st.rp > rk.PLACEMENT_CAP
    assert screen.r_outcome.text() == "VICTOIRE"
    rows = ctx.db.attempts("ranked")
    assert len(rows) == rk.PLACEMENT_MATCHES + 1 and rows[0]["details"]["won"]
    # Défaite : les PR baissent (protection de rang : pas sous Platine V)
    before = st.rp
    screen.start()
    answer_all(screen, right=False)
    st = ctx.ranked_state()
    assert not screen.last_result.won and st.rp < before
    assert st.rp >= 2000
    assert screen.r_outcome.text() == "DÉFAITE"


def test_ranked_abandon_counts_as_loss(app, ctx):
    from ui.ranked_screen import RankedScreen
    screen = RankedScreen(ctx)
    screen.start()
    screen.on_leave()
    st = ctx.ranked_state()
    assert st.matches == 1 and st.losses == 1 and not screen.running
