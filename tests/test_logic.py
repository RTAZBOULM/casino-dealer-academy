"""Tests de la logique métier (aucune interface)."""
import random
from datetime import date

import pytest

import config
from database import Database
from modules import blackjack as bj
from modules import card_training, chip_training, exam, mental_math, multiplication, progression
from modules.cards import Card, Shoe, full_deck


# ------------------------------------------------------------------ config
def test_format_and_parse_euros():
    assert config.format_euros(3750) == "37,50 €"
    assert config.format_euros(1000) == "10 €"
    assert config.format_euros(123450) == "1 234,50 €"
    assert config.parse_euros("37,5") == 3750
    assert config.parse_euros("37.50 €") == 3750
    assert config.parse_euros("abc") is None


# ------------------------------------------------------------------- cartes
def test_full_deck_and_shoe():
    assert len(full_deck()) == 52
    shoe = Shoe(6, random.Random(1))
    assert len(shoe) == 312
    for _ in range(250):
        shoe.draw()
    assert shoe.needs_shuffle


def test_training_deck_sums_to_180():
    deck = card_training.training_deck(random.Random(3))
    assert len(deck) == 36
    assert sum(c.pip_value for c in deck) == 180
    assert all(1 <= c.rank <= 9 for c in deck)


@pytest.mark.parametrize("ex,start,end,length", [("ex1", 0, 180, 36), ("ex2", 180, 0, 36),
                                                 ("ex3", 0, 0, 72)])
def test_card_exercise_full_run(ex, start, end, length):
    e = card_training.CardExercise(ex, "chaque", random.Random(5))
    assert e.cards_total == length
    assert e.start_total == start
    while not e.finished:
        assert e.submit(e.current.after).correct
    assert e.success
    assert e.steps[-1].after == end
    if ex == "ex3":
        assert e.steps[35].after == 180


def test_card_exercise_error_fails():
    e = card_training.CardExercise("ex1", "chaque", random.Random(5))
    res = e.submit(e.current.after + 1)
    assert not res.correct and e.failed and e.finished
    assert "Recommence" in res.explanation


def test_card_exercise_surprise_mode():
    e = card_training.CardExercise("ex3", "surprise", random.Random(9))
    assert e.steps[-1].checkpoint and e.steps[35].checkpoint
    assert sum(s.checkpoint for s in e.steps) < e.cards_total
    while not e.finished:
        if e.current.checkpoint:
            assert e.submit(e.current.after).correct
        else:
            e.advance()
    assert e.success


# --------------------------------------------------------------- questions
def test_mental_math_answers_are_consistent():
    rng = random.Random(11)
    for level in range(1, 5):
        for q in mental_math.series(level, rng, 30):
            assert q.check(q.answer_text().replace(" €", ""))


def test_multiplication_table_matches_document():
    t = multiplication.table()
    assert t[17][7] == 136          # 17 × 8
    assert t[35][19] == 700         # 35 × 20
    assert t[11][8] == 99
    q = multiplication.generate(1, random.Random(2))
    assert q.extra["mult"] in (5, 8)


def test_roulette_question():
    q = multiplication.generate_roulette(1, random.Random(4))
    assert q.money and q.answer % 100 == 0


# ------------------------------------------------------------------- jetons
def test_optimal_composition():
    assert chip_training.optimal_composition(18750) == {10000: 1, 5000: 1, 2500: 1, 1000: 1, 200: 1, 50: 1}
    # le glouton donnerait 25 + 10 + 5 ; l'optimal est 20 + 20
    assert chip_training.optimal_composition(4000) == {2000: 2}
    assert chip_training.total(chip_training.optimal_composition(123450)) == 123450
    with pytest.raises(ValueError):
        chip_training.optimal_composition(125)


def test_check_payment_messages():
    ok = chip_training.check_payment(2250, [2000, 200, 50])
    assert ok.exact and ok.adapted
    short = chip_training.check_payment(2250, [2000])
    assert not short.exact and "manque" in short.message
    many = chip_training.check_payment(2500, [500] * 5)
    assert many.exact and not many.adapted


# ---------------------------------------------------------------- blackjack
def H(*ranks, bet=1000):
    return bj.Hand(cards=[Card(r, "♠") for r in ranks], bet=bet)


def test_hand_values():
    assert bj.hand_value(H(1, 6).cards) == (17, True)
    assert bj.hand_value(H(1, 6, 10).cards) == (17, False)
    assert H(1, 13).is_blackjack
    assert H(10, 5, 9).is_bust
    assert H(1, 6).label() == "7/17"
    assert bj.announcement_ok("7/17", H(1, 6))
    assert bj.announcement_ok("17", H(1, 6))
    assert bj.announcement_ok("bj", H(1, 12))
    assert not bj.announcement_ok("16", H(1, 6))


def test_payouts():
    rules = bj.BlackjackRules()
    dealer = H(10, 8)
    assert bj.resolve(H(1, 13, bet=1500), dealer, rules).gain == 2250     # 15 € → 22,50 €
    rules65 = bj.BlackjackRules(blackjack_payout="6:5")
    assert bj.resolve(H(1, 13, bet=2500), dealer, rules65).gain == 3000   # 25 € → 30 €
    assert bj.resolve(H(1, 13, bet=700), dealer, rules).gain == 1050      # 7 € → 10,50 €
    win = bj.resolve(H(10, 10, bet=2000), dealer, rules)
    assert win.action == "payer" and win.gain == 2000
    push = bj.resolve(H(10, 8), dealer, rules)
    assert push.action == "egalite"
    lost_push = bj.resolve(H(10, 8), dealer, bj.BlackjackRules(push_rule="perdue"))
    assert lost_push.action == "ramasser"
    assert bj.resolve(H(10, 5, 9), H(10, 6, 10), rules).action == "ramasser"
    assert bj.resolve(H(10, 6, 5), H(1, 10), rules).action == "ramasser"   # 21 contre BJ
    assert bj.resolve(H(1, 10), H(1, 10), rules).action == "egalite"


def test_dealer_rules():
    s17 = bj.BlackjackRules()
    h17 = bj.BlackjackRules(dealer_hits_soft17=True)
    assert bj.dealer_should_hit(H(10, 6), s17)
    assert not bj.dealer_should_hit(H(1, 6), s17)
    assert bj.dealer_should_hit(H(1, 6), h17)
    assert not bj.dealer_should_hit(H(10, 7), h17)


def test_basic_strategy():
    up = lambda r: Card(r, "♥")
    assert bj.basic_strategy(H(10, 6), up(10), True, True) == "hit"
    assert bj.basic_strategy(H(10, 6), up(5), True, True) == "stand"
    assert bj.basic_strategy(H(6, 5), up(6), True, True) == "double"
    assert bj.basic_strategy(H(8, 8), up(10), True, True) == "split"
    assert bj.basic_strategy(H(10, 10), up(6), True, True) == "stand"
    assert bj.basic_strategy(H(6, 5), up(6), False, False) == "hit"


@pytest.mark.parametrize("seed", range(40))
def test_full_rounds_consistency(seed):
    rng = random.Random(seed)
    rules = bj.BlackjackRules(european=seed % 2 == 0)
    r = bj.Round(rules, bj.random_bets(3, 5, rules, rng), level=3, rng=rng)
    r.autoplay()
    assert r.phase == "settle"
    assert len(r.dealer.cards) >= 2
    if r.dealer_needs_to_play() and not r.dealer.is_blackjack:
        assert not bj.dealer_should_hit(r.dealer, rules)
    for s, h, hand in r.all_hands():
        assert len(hand.cards) >= 2
        out = r.outcome(s, h)
        assert out.action in ("payer", "ramasser", "egalite")
        assert out.gain % 50 == 0


def test_settlement_order_right_to_left():
    rng = random.Random(1)
    r = bj.Round(bj.BlackjackRules(), [1000, 2000, 3000], level=1, rng=rng)
    r.autoplay()
    assert [s for s, _ in r.settlement_order()] == [2, 1, 0]


def test_situation_round_has_winner():
    r = bj.situation_round(bj.BlackjackRules(), 2, 4, random.Random(8))
    assert any(r.outcome(s, h).action == "payer" for s, h, _ in r.all_hands())


# ---------------------------------------------------------- examen et XP
def test_exam_build_and_report():
    qs = exam.build_exam(rng=random.Random(2))
    assert len(qs) == exam.QUESTION_COUNT
    cats = {q.category for q in qs}
    assert cats == set(exam.CATEGORY_NAMES)
    recs = [exam.AnswerRecord(q.category, i % 5 != 0, 10.0) for i, q in enumerate(qs)]
    rep = exam.build_report(recs, len(qs), 250)
    assert rep.score == 80 and rep.verdict == "Maîtrisé"
    assert exam.verdict(49) == "Insuffisant" and exam.verdict(50) == "En progression"


def test_grades_and_xp():
    assert progression.grade_for(0).name == "Débutant"
    assert progression.grade_for(1600).name == "Croupier junior"
    assert progression.grade_for(9000).progress == 1.0
    assert progression.compute_xp("cards", 36, 0, 100, 200) > progression.compute_xp("cards", 36, 0, 300, 200)
    assert progression.compute_xp("mental", 0, 0) == 0
    days = ["2026-11-28", "2026-11-29", "2026-11-30"]
    assert progression.day_streak(days, date(2026, 11, 30)) == 3
    assert progression.day_streak(days, date(2026, 12, 5)) == 0


def test_database_roundtrip():
    db = Database(":memory:")
    db.add_attempt("cards", "ex3", 1, 150.0, 72, 0, True, 120, {"x": 1})
    db.add_attempt("mental", "", 1, 30.0, 8, 2, False, 30)
    s = db.summary()
    assert s["attempts"] == 2 and s["xp"] == 150 and s["best_time"] == 150.0
    assert round(s["rate"]) == 98
    db.set("rules", {"blackjack_payout": "6:5"})
    assert db.rules()["blackjack_payout"] == "6:5"
    objs = progression.objectives(db)
    assert objs[1][1] and objs[2][1]


# ----------------------------------------------------------------- classé
from modules import ranked as rk  # noqa: E402


def test_rank_tiers():
    assert rk.rank_for(0).label == "Cuivre V"
    assert rk.rank_for(99).label == "Cuivre V"
    assert rk.rank_for(100).label == "Cuivre IV"
    assert rk.rank_for(499).label == "Cuivre I"
    assert rk.rank_for(500).label == "Bronze V"
    assert rk.rank_for(1745).label == "Or III"
    assert rk.rank_for(3499).label == "Diamant I"
    r = rk.rank_for(3500)
    assert r.label == "Champion" and r.next_floor is None and r.progress == 1.0
    assert rk.rank_for(450).next_label == "Bronze V"
    assert rk.rank_for(3450).next_label == "Champion"
    assert rk.rank_for(1745).progress == pytest.approx(0.45)


def test_rp_delta_bounds():
    assert rk.rp_delta(100) == 30
    assert rk.rp_delta(60) == 20
    assert rk.rp_delta(59) == -15
    assert rk.rp_delta(0) == -30
    assert rk.rp_delta(100, win_streak=1) == 32
    assert rk.rp_delta(100, win_streak=10) == 36
    assert rk.rp_delta(40, win_streak=5) == -20


def test_bands_follow_rank():
    assert rk.band_for(0, placed=False).name == "Moyen"
    assert rk.band_for(300).name == "Facile"
    assert rk.band_for(1200).name == "Moyen"
    assert rk.band_for(2100).name == "Difficile"
    qs = exam.build_exam(None, random.Random(3), rk.RANKED_PLAN, rk.BANDS[2].levels)
    assert len(qs) == rk.RANKED_QUESTIONS == 12


def test_placement():
    st = rk.RankedState()
    for score in [80, 60, 40, 70, 50]:
        res = rk.apply_match(st, score)
    assert st.placed and res.placement_done and st.rp == 1200
    assert st.label == "Argent III" and st.matches == 5 and st.wins == 3
    st2 = rk.RankedState()
    for _ in range(5):
        rk.apply_match(st2, 100)
    assert st2.rp == rk.PLACEMENT_CAP


def test_promotion_demotion_and_floor():
    st = rk.RankedState(rp=90, placed=True)
    res = rk.apply_match(st, 100)
    assert res.promoted and st.rp == 120 and res.new_rank.label == "Cuivre IV"
    res = rk.apply_match(st, 0)
    assert res.demoted and st.rp == 90 and st.streak == 0
    st = rk.RankedState(rp=10, placed=True)
    rk.apply_match(st, 0)
    assert st.rp == 0


def test_streak_bonus():
    st = rk.RankedState(rp=200, placed=True)
    deltas = [rk.apply_match(st, 60).delta for _ in range(5)]
    assert deltas == [20, 22, 24, 26, 26]


def test_rank_shield_after_tier_up():
    st = rk.RankedState(rp=490, placed=True)
    res = rk.apply_match(st, 100)
    assert res.tier_up and st.shield == rk.SHIELD_MATCHES and st.rp == 520
    res = rk.apply_match(st, 0)            # protégé : reste à Bronze V
    assert res.shielded and st.rp == 500 and st.shield == 1
    rk.apply_match(st, 0)                  # dernière partie protégée
    assert st.rp == 500 and st.shield == 0
    rk.apply_match(st, 0)                  # plus de protection
    assert st.rp == 470 and st.label == "Cuivre I"


def test_ranked_state_roundtrip_and_db():
    st = rk.RankedState(rp=1234, matches=9, wins=6, losses=3, streak=2, best_rp=1300,
                        shield=1, placed=True, placement=[50, 60, 70, 80, 90])
    assert rk.RankedState.from_dict(st.to_dict()) == st
    assert rk.RankedState.from_dict(None) == rk.RankedState()
    db = Database(":memory:")
    db.set("ranked", st.to_dict())
    db.reset()
    assert db.get("ranked") is None
