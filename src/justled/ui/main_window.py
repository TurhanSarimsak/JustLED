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
from justled.ui.device_service import DeviceService
from justled.ui.pages import DevicesPage, EffectsPage, WidgetPage
from justled.ui.theme import COLORS

# Henüz yazılmamış sayfalar: (başlık, alt başlık, boş durum mesajı)
PLACEHOLDER_PAGES = {
    "Ayarlar": ("Bağlantılar ve tercihler", "Ayarlar yakında."),
}

# Menüdeki sayfa sırası
PAGES = ["Cihazlar", "Efektler", "Widget", "Ayarlar"]


class Page(QWidget):
    """Başlık + boş durum kartından oluşan yer tutucu sayfa."""

    def __init__(self, title: str, subtitle: str, empty_text: str) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(32, 28, 32, 28)
        layout.setSpacing(4)

        layout.addWidget(QLabel(title, objectName="PageTitle"))
        layout.addWidget(QLabel(subtitle, objectName="PageSubtitle"))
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


def placeholder(title: str) -> Page:
    subtitle, empty_text = PLACEHOLDER_PAGES[title]
    return Page(title, subtitle, empty_text)


class MainWindow(QMainWindow):
    """Sol menülü ana pencere; sayfalar add_page ile eklenir."""

    def __init__(self, service: DeviceService) -> None:
        super().__init__()
        self.service = service
        self.setWindowTitle(APP_NAME)
        self.resize(1280, 780)
        self.setMinimumSize(980, 600)

        root = QWidget()
        root_layout = QHBoxLayout(root)
        root_layout.setContentsMargins(0, 0, 0, 0)
        root_layout.setSpacing(0)

        self.pages = QStackedWidget()
        self.nav_group = QButtonGroup(self)
        self.nav_group.setExclusive(True)
        self.nav_group.idClicked.connect(self.pages.setCurrentIndex)
        root_layout.addWidget(self._build_sidebar())
        root_layout.addWidget(self.pages, 1)
        self.setCentralWidget(root)

        self.devices_page = DevicesPage(service)
        self.add_page("Cihazlar", self.devices_page)
        self.effects_page = EffectsPage(service)
        self.add_page("Efektler", self.effects_page)
        self.widget_page = WidgetPage(service)
        self.add_page("Widget", self.widget_page)
        self.add_page("Ayarlar", placeholder("Ayarlar"))
        self.nav_group.button(0).setChecked(True)

        service.errorsChanged.connect(self._update_status)
        self._update_status(service.errors() if service.is_ready() else None)

    def shutdown(self) -> None:
        """Kapanışta efekti durdurur ve masaüstü widget'ını gizler."""
        self.effects_page.stop()
        widget = self.widget_page.desktop_widget
        if widget is not None:
            widget.hide()

    def add_page(self, title: str, widget: QWidget) -> int:
        """Menüye bir düğme ve yığına bir sayfa ekler; sayfa indeksini döndürür."""
        index = self.pages.addWidget(widget)
        button = QPushButton(title, objectName="NavButton")
        button.setCheckable(True)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.nav_group.addButton(button, index)
        self._nav_layout.addWidget(button)
        return index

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
        self._nav_layout = QVBoxLayout()
        self._nav_layout.setContentsMargins(0, 0, 0, 0)
        self._nav_layout.setSpacing(0)
        layout.addLayout(self._nav_layout)
        layout.addStretch(1)

        self.status_label = QLabel(objectName="StatusLine")
        self.status_label.setTextFormat(Qt.TextFormat.RichText)
        self.status_label.setWordWrap(True)
        self.status_label.setStyleSheet(
            f"color: {COLORS['text_muted']}; background: transparent; padding: 0 20px;"
        )
        layout.addWidget(self.status_label)
        layout.addWidget(QLabel(f"v{__version__}", objectName="Version"))
        return sidebar

    def _update_status(self, errors: dict[str, str] | None) -> None:
        """Kenar çubuğundaki bağlantı durumunu günceller."""
        names = [b.name for b in self.service.manager.backends]
        if errors is None:
            color, text = COLORS["warning"], "Bağlanıyor…"
        elif "openrgb" in names:
            ok = "openrgb" not in errors
            color = COLORS["success"] if ok else COLORS["danger"]
            text = "OpenRGB bağlı" if ok else "OpenRGB bağlı değil"
            if not ok:
                self.status_label.setToolTip(errors["openrgb"])
            else:
                self.status_label.setToolTip("")
        elif "mock" in names:
            color, text = COLORS["accent"], "Demo modu"
        else:
            color, text = COLORS["text_muted"], "Arka uç yok"
        self.status_label.setText(f"<span style='color:{color}'>●</span>&nbsp; {text}")

    @property
    def status_text(self) -> str:
        return self.status_label.text()
