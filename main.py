"""CASINO DEALER ACADEMY — point d'entrée.

Lancement :  .venv\\Scripts\\python main.py
"""
from __future__ import annotations

import sys

from PySide6.QtGui import QGuiApplication
from PySide6.QtWidgets import QApplication

from config import APP_NAME
from database import Database
from ui.context import AppContext
from ui.main_window import MainWindow
from ui.theme import STYLESHEET, font


def build_app(argv=None):
    """Crée l'application et la fenêtre principale (utilisé aussi par les tests)."""
    app = QApplication.instance() or QApplication(argv or sys.argv)
    app.setApplicationName(APP_NAME)
    app.setStyle("Fusion")
    app.setFont(font(size=10))
    app.setStyleSheet(STYLESHEET)
    ctx = AppContext(Database())
    win = MainWindow(ctx)
    return app, win


def main() -> int:
    app, win = build_app()
    screen = QGuiApplication.primaryScreen().availableGeometry()
    if screen.width() < 1500 or screen.height() < 940:
        win.showMaximized()
    else:
        win.resize(1480, 920)
        win.move(screen.center() - win.rect().center())
        win.show()
    return app.exec()


if __name__ == "__main__":
    sys.exit(main())
