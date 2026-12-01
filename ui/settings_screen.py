"""Réglages : règles de paiement du blackjack, son, animations, remise à zéro."""
from __future__ import annotations

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFormLayout, QHBoxLayout, QMessageBox,
                               QSpinBox, QVBoxLayout, QWidget)

from config import DEFAULT_RULES, DEFAULT_SETTINGS

from .widgets import Feedback, Panel, ScreenHeader, button, label


def combo(items: list[tuple[object, str]]) -> QComboBox:
    c = QComboBox()
    for value, text in items:
        c.addItem(text, value)
    return c


def set_combo(c: QComboBox, value) -> None:
    i = c.findData(value)
    if i >= 0:
        c.setCurrentIndex(i)


class SettingsScreen(QWidget):
    back = Signal()

    def __init__(self, ctx, parent=None):
        super().__init__(parent)
        self.ctx = ctx
        root = QVBoxLayout(self)
        root.setContentsMargins(6, 4, 6, 4)
        root.setSpacing(14)
        header = ScreenHeader("Réglages", "Règles de la table et préférences")
        header.back.connect(self.back.emit)
        root.addWidget(header)
        body = QHBoxLayout()
        body.setSpacing(16)
        root.addLayout(body, 1)

        rules = Panel(gold=True)
        rules.lay.addWidget(label("RÈGLES DU BLACKJACK", "Section"))
        form = QFormLayout()
        form.setSpacing(14)
        form.setLabelAlignment(Qt.AlignRight | Qt.AlignVCenter)
        self.payout = combo([("3:2", "3 contre 2 (classique)"), ("6:5", "6 contre 5"),
                             ("1:1", "1 contre 1")])
        form.addRow("Paiement du blackjack", self.payout)
        self.style = combo([(True, "Européennes (pas de carte cachée)"),
                            (False, "Américaines (carte cachée, vérification du BJ)")])
        form.addRow("Règles", self.style)
        self.soft17 = QCheckBox("Le croupier tire sur 17 souple (As + 6)")
        form.addRow("Croupier", self.soft17)
        self.push = combo([("rendue", "Égalité : la mise est rendue"),
                           ("perdue", "Égalité : le croupier gagne")])
        form.addRow("Égalités", self.push)
        self.decks = QSpinBox()
        self.decks.setRange(1, 8)
        self.decks.setSuffix(" jeu(x)")
        form.addRow("Sabot", self.decks)
        self.double = QCheckBox("Les joueurs peuvent doubler (Intermédiaire et Expert)")
        form.addRow("Doubler", self.double)
        self.split = QCheckBox("Les joueurs peuvent séparer les paires (Expert)")
        form.addRow("Séparer", self.split)
        self.players = QSpinBox()
        self.players.setRange(1, 5)
        self.players.setSuffix(" joueur(s)")
        form.addRow("Joueurs (Intermédiaire)", self.players)
        rules.lay.addLayout(form)
        rules.lay.addStretch(1)
        body.addWidget(rules, 3)

        prefs = Panel()
        prefs.lay.addWidget(label("PRÉFÉRENCES", "Section"))
        pform = QFormLayout()
        pform.setSpacing(14)
        self.sound = QCheckBox("Sons de cartes et de jetons")
        pform.addRow("Son", self.sound)
        self.speed = combo([(0.6, "Rapide"), (1.0, "Normale"), (1.5, "Lente")])
        pform.addRow("Animations", self.speed)
        prefs.lay.addLayout(pform)
        prefs.lay.addSpacing(20)
        save = button("Enregistrer les réglages", "Primary")
        save.setMinimumHeight(48)
        save.clicked.connect(self.save)
        prefs.lay.addWidget(save)
        defaults = button("Revenir aux réglages par défaut")
        defaults.clicked.connect(self.defaults)
        prefs.lay.addWidget(defaults)
        self.feedback = Feedback()
        prefs.lay.addWidget(self.feedback)
        prefs.lay.addStretch(1)
        prefs.lay.addWidget(label("ZONE SENSIBLE", "Dim"))
        reset = button("Remettre le profil à zéro", "Danger")
        reset.clicked.connect(self.reset_profile)
        prefs.lay.addWidget(reset)
        body.addWidget(prefs, 2)
        self.load()

    def on_enter(self) -> None:
        self.load()
        self.feedback.show_message("", "info")

    def load(self, rules: dict | None = None, settings: dict | None = None) -> None:
        r = rules or self.ctx.db.rules()
        s = settings or self.ctx.settings
        set_combo(self.payout, r["blackjack_payout"])
        set_combo(self.style, r["european"])
        self.soft17.setChecked(r["dealer_hits_soft17"])
        set_combo(self.push, r["push_rule"])
        self.decks.setValue(int(r["decks"]))
        self.double.setChecked(r["allow_double"])
        self.split.setChecked(r["allow_split"])
        self.players.setValue(int(s.get("bj_players", 4)))
        self.sound.setChecked(bool(s.get("sound", True)))
        set_combo(self.speed, float(s.get("animation_speed", 1.0)))

    def save(self) -> None:
        rules = {
            "decks": self.decks.value(),
            "blackjack_payout": self.payout.currentData(),
            "dealer_hits_soft17": self.soft17.isChecked(),
            "european": self.style.currentData(),
            "push_rule": self.push.currentData(),
            "allow_double": self.double.isChecked(),
            "allow_split": self.split.isChecked(),
        }
        settings = dict(self.ctx.settings)
        settings.update({"sound": self.sound.isChecked(),
                         "animation_speed": self.speed.currentData(),
                         "bj_players": self.players.value()})
        self.ctx.save(settings, rules)
        self.feedback.show_message("✔  Réglages enregistrés. Ils s'appliquent au prochain coup.", "ok")

    def defaults(self) -> None:
        self.load(dict(DEFAULT_RULES), dict(DEFAULT_SETTINGS))
        self.feedback.show_message("Réglages par défaut chargés : cliquez sur « Enregistrer ».", "warn")

    def reset_profile(self) -> None:
        box = QMessageBox(self)
        box.setWindowTitle("Remettre le profil à zéro")
        box.setText("Tous vos essais, votre expérience et votre grade seront effacés.\n"
                    "Cette action est définitive. Continuer ?")
        box.setIcon(QMessageBox.Warning)
        box.setStandardButtons(QMessageBox.Yes | QMessageBox.No)
        box.setDefaultButton(QMessageBox.No)
        box.button(QMessageBox.Yes).setText("Oui, tout effacer")
        box.button(QMessageBox.No).setText("Annuler")
        if box.exec() == QMessageBox.Yes:
            self.ctx.db.reset()
            self.ctx.xp_changed.emit()
            self.feedback.show_message("Profil remis à zéro.", "warn")
