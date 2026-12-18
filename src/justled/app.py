"""Uygulama giriş noktası."""

from __future__ import annotations

import sys

from PySide6.QtWidgets import QApplication

from justled import APP_NAME, __version__
from justled.ui.main_window import MainWindow
from justled.ui.theme import apply_theme


def create_app(argv: list[str] | None = None) -> QApplication:
    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    apply_theme(app)
    return app


def main() -> int:
    app = create_app()
    window = MainWindow()
    window.show()
    return app.exec()
