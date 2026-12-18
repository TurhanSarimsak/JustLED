"""Uygulamanın koyu teması: renk paleti ve Qt stil sayfası."""

from __future__ import annotations

from PySide6.QtGui import QFont
from PySide6.QtWidgets import QApplication

# Palet: tek yerden yönetilir, widget'lar ve QSS aynı değerleri kullanır.
COLORS = {
    "bg": "#0f1115",
    "surface": "#171a21",
    "surface_alt": "#1f232c",
    "border": "#2a2f3a",
    "text": "#e6e8ee",
    "text_muted": "#8a91a1",
    "accent": "#7c5cff",
    "accent_hover": "#9178ff",
    "success": "#3ecf8e",
    "warning": "#f5a524",
    "danger": "#f05252",
}

STYLESHEET = """
QWidget {{
    background: {bg};
    color: {text};
    font-size: 10pt;
}}
#Sidebar {{
    background: {surface};
    border-right: 1px solid {border};
}}
#Logo {{
    font-size: 16pt;
    font-weight: 700;
    padding: 18px 20px 22px 20px;
    background: transparent;
}}
#NavButton {{
    background: transparent;
    border: none;
    border-radius: 8px;
    color: {text_muted};
    padding: 10px 14px;
    margin: 2px 10px;
    text-align: left;
    font-weight: 500;
}}
#NavButton:hover {{
    background: {surface_alt};
    color: {text};
}}
#NavButton:checked {{
    background: {accent};
    color: white;
}}
#PageTitle {{
    font-size: 20pt;
    font-weight: 700;
    background: transparent;
}}
#PageSubtitle, #Muted {{
    color: {text_muted};
    background: transparent;
}}
#Card {{
    background: {surface};
    border: 1px solid {border};
    border-radius: 14px;
}}
#Version {{
    color: {text_muted};
    font-size: 8pt;
    padding: 12px 20px;
    background: transparent;
}}
QPushButton#Primary {{
    background: {accent};
    color: white;
    border: none;
    border-radius: 8px;
    padding: 8px 18px;
    font-weight: 600;
}}
QPushButton#Primary:hover {{
    background: {accent_hover};
}}
QScrollBar:vertical {{
    background: transparent;
    width: 10px;
}}
QScrollBar::handle:vertical {{
    background: {border};
    border-radius: 5px;
    min-height: 30px;
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    height: 0;
}}
""".format(**COLORS)


def apply_theme(app: QApplication) -> None:
    app.setStyle("Fusion")
    font = QFont("Segoe UI Variable Text")
    font.setStyleHint(QFont.StyleHint.SansSerif)
    app.setFont(font)
    app.setStyleSheet(STYLESHEET)
