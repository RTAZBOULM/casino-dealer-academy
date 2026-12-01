"""Thème visuel : polices et feuille de style Qt (QSS)."""
from __future__ import annotations

from PySide6.QtGui import QFont

from config import COLORS as C

TITLE_FONT = "Georgia"
BODY_FONT = "Segoe UI"
NUM_FONT = "Bahnschrift"


def font(family: str = BODY_FONT, size: int = 11, bold: bool = False,
         spacing: float = 0.0) -> QFont:
    f = QFont(family)
    f.setPointSizeF(size)
    f.setBold(bold)
    if spacing:
        f.setLetterSpacing(QFont.AbsoluteSpacing, spacing)
    return f


STYLESHEET = f"""
QWidget {{
    background: transparent;
    color: {C['text']};
    font-family: "{BODY_FONT}";
    font-size: 11pt;
}}
QMainWindow, #Root {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:1,
        stop:0 #0B100E, stop:0.55 {C['bg']}, stop:1 #0A1A12);
}}
QToolTip {{
    background: {C['bg_panel_2']}; color: {C['text']};
    border: 1px solid {C['gold_dark']}; padding: 6px;
}}
#Panel, QFrame#Panel {{
    background: rgba(21, 28, 25, 0.92);
    border: 1px solid {C['border']};
    border-radius: 14px;
}}
#PanelGold {{
    background: rgba(21, 28, 25, 0.95);
    border: 1px solid {C['gold_dark']};
    border-radius: 14px;
}}
QLabel#Title {{
    font-family: "{TITLE_FONT}"; font-size: 22pt; color: {C['gold']};
    letter-spacing: 3px;
}}
QLabel#Subtitle {{ color: {C['text_dim']}; font-size: 10.5pt; }}
QLabel#Section {{
    font-family: "{TITLE_FONT}"; font-size: 13pt; color: {C['gold_light']};
    letter-spacing: 1px;
}}
QLabel#Dim {{ color: {C['text_dim']}; }}
QLabel#Big {{
    font-family: "{NUM_FONT}"; font-size: 30pt; color: {C['text']};
}}
QLabel#Question {{
    font-family: "{NUM_FONT}"; font-size: 26pt; color: {C['text']};
}}
QLabel#Instruction {{
    font-family: "{TITLE_FONT}"; font-size: 14pt; color: {C['gold_light']};
}}

QPushButton {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #232D29, stop:1 #18201D);
    border: 1px solid {C['gold_dark']};
    border-radius: 9px;
    padding: 9px 18px;
    color: {C['gold_light']};
    font-weight: 600;
    letter-spacing: 0.5px;
}}
QPushButton:hover {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #2E3A34, stop:1 #1E2723);
    border: 1px solid {C['gold']};
    color: #FFF3C4;
}}
QPushButton:pressed {{ background: #121815; }}
QPushButton:disabled {{
    color: #5D6661; border: 1px solid #2A3330; background: #141A17;
}}
QPushButton#Primary {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {C['gold_light']}, stop:0.5 {C['gold']}, stop:1 {C['gold_dark']});
    color: #1B1406; border: 1px solid #F6E3A1;
}}
QPushButton#Primary:hover {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFF0B8, stop:0.5 #E7C24C, stop:1 #B08D25);
}}
QPushButton#Primary:disabled {{ background: #3A3420; color: #6E6448; border: 1px solid #4A4128; }}
QPushButton#Orange {{
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 #FFAE5C, stop:1 #D2701A);
    color: #1E1005; border: 1px solid #FFC58A;
}}
QPushButton#Danger {{ border: 1px solid #8E3A35; color: #F1A39C; }}
QPushButton#Danger:hover {{ border: 1px solid {C['ko']}; color: #FFD0CB; }}
QPushButton#Ghost {{
    background: transparent; border: 1px solid transparent; color: {C['text_dim']};
}}
QPushButton#Ghost:hover {{ color: {C['gold_light']}; border: 1px solid {C['border']}; }}
QPushButton#Seg {{
    border-radius: 7px; padding: 7px 10px; color: {C['text_dim']};
    border: 1px solid {C['border']}; background: #141A17;
}}
QPushButton#Seg:checked {{
    color: #1B1406; border: 1px solid {C['gold_light']};
    background: qlineargradient(x1:0, y1:0, x2:0, y2:1, stop:0 {C['gold_light']}, stop:1 {C['gold']});
}}

QLineEdit {{
    background: #0B0F0D;
    border: 2px solid {C['gold_dark']};
    border-radius: 10px;
    padding: 8px 14px;
    font-family: "{NUM_FONT}";
    font-size: 20pt;
    color: #FFFFFF;
    selection-background-color: {C['gold_dark']};
}}
QLineEdit:focus {{ border: 2px solid {C['gold_light']}; }}
QLineEdit:disabled {{ color: #59615D; border: 2px solid #2A3330; }}

QComboBox, QSpinBox, QDoubleSpinBox {{
    background: #0F1412; border: 1px solid {C['border']}; border-radius: 8px;
    padding: 6px 10px; min-width: 150px;
}}
QComboBox:hover, QSpinBox:hover {{ border: 1px solid {C['gold_dark']}; }}
QComboBox QAbstractItemView {{
    background: {C['bg_panel_2']}; border: 1px solid {C['gold_dark']};
    selection-background-color: {C['gold_dark']}; selection-color: #fff;
}}
QCheckBox {{ spacing: 10px; }}
QCheckBox::indicator {{
    width: 20px; height: 20px; border-radius: 5px;
    border: 1px solid {C['gold_dark']}; background: #0F1412;
}}
QCheckBox::indicator:checked {{ background: {C['gold']}; border: 1px solid {C['gold_light']}; }}

QProgressBar {{
    background: #0B0F0D; border: 1px solid {C['border']}; border-radius: 6px;
    height: 12px; text-align: center; color: transparent;
}}
QProgressBar::chunk {{
    border-radius: 5px;
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 {C['gold_dark']}, stop:1 {C['gold_light']});
}}
QProgressBar#Countdown::chunk {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #C2551C, stop:1 {C['orange']});
}}

QTableWidget {{
    background: #0F1412; alternate-background-color: #131A17;
    gridline-color: {C['border']}; border: 1px solid {C['border']}; border-radius: 8px;
    font-size: 10.5pt;
}}
QHeaderView::section {{
    background: #1B2420; color: {C['gold_light']}; border: none;
    border-bottom: 1px solid {C['gold_dark']}; padding: 6px; font-weight: 600;
}}
QTableCornerButton::section {{ background: #1B2420; border: none; }}
QListWidget {{
    background: #0F1412; border: 1px solid {C['border']}; border-radius: 8px;
    font-size: 10pt; padding: 4px;
}}
QListWidget::item {{ padding: 4px 2px; border-bottom: 1px solid #18201D; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: #2E3934; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: {C['gold_dark']}; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QScrollBar:horizontal {{ background: transparent; height: 10px; margin: 2px; }}
QScrollBar::handle:horizontal {{ background: #2E3934; border-radius: 4px; min-width: 30px; }}
QTabWidget::pane {{ border: 1px solid {C['border']}; border-radius: 8px; top: -1px; }}
QTabBar::tab {{
    background: #141A17; color: {C['text_dim']}; padding: 8px 16px;
    border: 1px solid {C['border']}; border-bottom: none;
    border-top-left-radius: 8px; border-top-right-radius: 8px; margin-right: 3px;
}}
QTabBar::tab:selected {{ color: {C['gold_light']}; background: #1E2824; border-color: {C['gold_dark']}; }}
QMessageBox {{ background: {C['bg_panel']}; }}
QMessageBox QLabel {{ color: {C['text']}; }}
"""
