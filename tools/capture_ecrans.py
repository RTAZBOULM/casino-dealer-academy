"""Capture des écrans de l'application en PNG (vérification visuelle).

Usage : .venv\\Scripts\\python tools\\capture_ecrans.py <dossier_sortie> [écran ...]

Utilise une base temporaire en mémoire pour ne pas toucher aux vrais résultats.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QEventLoop, QTimer  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import database  # noqa: E402
from ui.context import AppContext  # noqa: E402
from ui.main_window import MainWindow  # noqa: E402
from ui.theme import STYLESHEET, font  # noqa: E402


def wait(ms: int) -> None:
    loop = QEventLoop()
    QTimer.singleShot(ms, loop.quit)
    loop.exec()


def drive_blackjack(screen, stop_state: str, max_steps: int = 400) -> None:
    """Joue un coup avec les bonnes réponses jusqu'à l'état demandé."""
    from modules import blackjack as bj
    from modules import chip_training as ct
    screen.new_round()
    for _ in range(max_steps):
        wait(40)
        if screen.queue.running:
            continue
        st = screen.state
        if st == stop_state or st == "done":
            if st == "pay":  # on pose une partie du paiement pour la capture
                comp = ct.optimal_composition(screen.pay_outcome.gain)
                for v in list(comp)[:2]:
                    screen._rack_pick(v)
            return
        if st in ("deal", "player_action", "collect_bust"):
            screen._main_action()
        elif st == "announce":
            t = screen._announce_target
            hand = screen.round.dealer if t[0] == "dealer" else screen.round.hand_at(t[1], t[2])
            screen.answer.setText("bj" if hand.is_blackjack else str(hand.total))
            screen._submit_announcement()
        elif st == "dealer_decide":
            screen._dealer_choice(bj.dealer_should_hit(screen.round.dealer, screen.ctx.rules()))
        elif st == "settle":
            s, h = screen.settle_list[0]
            screen._settle_choice(screen.round.outcome(s, h).action)
        elif st == "pay":
            for v, k in ct.optimal_composition(screen.pay_outcome.gain).items():
                for _ in range(k):
                    screen._rack_pick(v)
            screen._validate_payment()


def seed_demo(db) -> None:
    """Remplit la base en mémoire avec des essais fictifs (captures uniquement)."""
    import random
    from datetime import datetime, timedelta
    rng = random.Random(3)
    start = datetime.now() - timedelta(days=12)
    for i in range(40):
        when = (start + timedelta(hours=7 * i)).isoformat(timespec="seconds")
        mod = rng.choice(["cards", "mental", "multiplication", "chips", "blackjack"])
        ex = rng.choice(["ex1", "ex2", "ex3"]) if mod == "cards" else "niveau 2"
        ok = rng.random() < 0.4 + i / 70
        correct = rng.randint(6, 10) if mod != "cards" else rng.randint(20, 72)
        db.add_attempt(mod, ex, 2, rng.uniform(260, 140) - i * 2, correct,
                       0 if ok else rng.randint(1, 3), ok, rng.randint(20, 90),
                       created_at=when)
    from modules.ranked import RankedState
    db.set("ranked", RankedState(rp=1785, matches=23, wins=14, losses=9, streak=2,
                                 best_rp=1810, placed=True,
                                 placement=[70, 55, 80, 65, 60]).to_dict())


def main() -> int:
    out = Path(sys.argv[1] if len(sys.argv) > 1 else "captures")
    out.mkdir(parents=True, exist_ok=True)
    screens = sys.argv[2:] or ["menu"]
    app = QApplication(sys.argv[:1])
    app.setStyle("Fusion")
    app.setFont(font(size=10))
    app.setStyleSheet(STYLESHEET)
    ctx = AppContext(database.Database(":memory:"))
    ctx.sound.enabled = False
    win = MainWindow(ctx)
    win.resize(1480, 920)
    win.show()
    wait(400)
    if "--demo-data" in screens:
        screens.remove("--demo-data")
        seed_demo(ctx.db)
    for name in screens:
        key, _, action = name.partition(":")
        win.show_screen(key)
        wait(400)
        w = win.screens[key]
        if key == "blackjack" and action.startswith("jusqua_"):
            drive_blackjack(w, action.split("_", 1)[1])
            wait(600)
        elif action and hasattr(w, "demo"):
            w.demo(action)
            wait(2500)
        path = out / f"{name.replace(':', '_')}.png"
        win.grab().save(str(path))
        print("capture :", path)
    return 0


if __name__ == "__main__":
    sys.exit(main())
