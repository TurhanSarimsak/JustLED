"""Ana pencere: sol menü + sayfalar."""

from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QPushButton,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from justled import APP_NAME, __version__
from justled.ui.theme import COLORS

# (sayfa başlığı, alt başlık, boş durum mesajı)
PAGES = [
    (
        "Cihazlar",
        "Bağlı tüm RGB cihazları",
        "Henüz cihaz bulunamadı. OpenRGB bağlantısı Adım 3'te gelecek.",
    ),
    ("Efektler", "Tüm cihazlarda senkron efektler", "Efekt motoru Adım 6'da gelecek."),
    ("Widget", "Masaüstü şarj ve LED paneli", "Masaüstü widget'ı Adım 8'de gelecek."),
    ("Ayarlar", "Bağlantılar ve tercihler", "Ayarlar yakında."),
]


class Page(QWidget):
    def __init__(self, title: str, subtitle: str, empty_text: str) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(36, 32, 36, 32)
        layout.setSpacing(4)

        title_label = QLabel(title, objectName="PageTitle")
        subtitle_label = QLabel(subtitle, objectName="PageSubtitle")
        layout.addWidget(title_label)
        layout.addWidget(subtitle_label)
        layout.addSpacing(24)

        card = QFrame(objectName="Card")
        card_layout = QVBoxLayout(card)
        card_layout.setContentsMargins(24, 40, 24, 40)
        empty = QLabel(empty_text, objectName="Muted")
        empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        empty.setWordWrap(True)
        card_layout.addWidget(empty)
        layout.addWidget(card)
        layout.addStretch(1)


class MainWindow(QMainWindow):
    def __init__(self) -> None:
        super().__init__()
        self.setWindowTitle(APP_NAME)
        self.resize(1100, 700)
        self.setMinimumSize(820, 520)

        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.pages = QStackedWidget()
        sidebar = self._build_sidebar()

        for title, subtitle, empty_text in PAGES:
            self.pages.addWidget(Page(title, subtitle, empty_text))

        root_layout.addWidget(sidebar)
        root_layout.addWidget(self.pages, 1)
        self.setCentralWidget(root)

    def _build_sidebar(self) -> QWidget:
        sidebar = QFrame(objectName="Sidebar")
        sidebar.setFixedWidth(220)
        layout = QVBoxLayout(sidebar)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        accent = COLORS["accent"]
        layout.addWidget(
            QLabel(f"<span style='color:{accent}'>●</span> {APP_NAME}", objectName="Logo")
        )

        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        for index, (title, _, _) in enumerate(PAGES):
            button = QPushButton(title, objectName="NavButton")
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            self.nav_group.addButton(button, index)
            layout.addWidget(button)
        self.nav_group.button(0).setChecked(True)
        self.nav_group.idClicked.connect(self.pages.setCurrentIndex)

        layout.addStretch(1)
        layout.addWidget(QLabel(f"v{__version__}", objectName="Version"))
        return sidebar
