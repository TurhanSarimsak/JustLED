"""Çerçevesiz, yarı saydam masaüstü widget penceresi."""

from __future__ import annotations

from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QPoint, QRect, QSettings, Qt, Signal
from PySide6.QtGui import QAction, QActionGroup, QGuiApplication, QMouseEvent
from PySide6.QtWidgets import QMenu, QVBoxLayout, QWidget

from justled.ui.theme import COLORS
from justled.widget.panel import SHADOW, WidgetPanel
from justled.widget.settings import (
    PIN_MODES,
    WidgetSettings,
    clamp_opacity,
    default_settings,
)

if TYPE_CHECKING:
    from PySide6.QtGui import QCloseEvent, QContextMenuEvent

SNAP_DISTANCE = 16
EDGE_GAP = 24
OPACITY_STEPS: tuple[int, ...] = (100, 90, 80, 70)

MENU_QSS = f"""
QMenu {{
    background: {COLORS["surface"]};
    border: 1px solid {COLORS["border"]};
    border-radius: 10px;
    padding: 6px;
    color: {COLORS["text"]};
}}
QMenu::item {{
    padding: 7px 26px 7px 14px;
    border-radius: 6px;
    background: transparent;
}}
QMenu::item:selected {{ background: {COLORS["surface_alt"]}; }}
QMenu::item:disabled {{ color: {COLORS["text_muted"]}; }}
QMenu::separator {{ height: 1px; background: {COLORS["border"]}; margin: 5px 8px; }}
QMenu::indicator {{ width: 14px; height: 14px; left: 4px; }}
QMenu::indicator:checked {{
    image: none;
    background: {COLORS["accent"]};
    border-radius: 4px;
    margin: 4px;
}}
"""


def styled_menu(parent: QWidget | None = None, title: str = "") -> QMenu:
    """Uygulama temasına uygun, yuvarlak köşeli menü."""
    menu = QMenu(title, parent)
    menu.setWindowFlags(
        menu.windowFlags()
        | Qt.WindowType.FramelessWindowHint
        | Qt.WindowType.NoDropShadowWindowHint
    )
    menu.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    menu.setStyleSheet(MENU_QSS)
    return menu


def snap_to_edges(pos: QPoint, size: tuple[int, int], area: QRect, margin: int = 0) -> QPoint:
    """Görünen kenarlar ekran kenarına SNAP_DISTANCE kadar yakınsa yapıştırır."""
    width, height = size
    x, y = pos.x(), pos.y()
    left, top = x + margin, y + margin
    right, bottom = x + width - margin, y + height - margin
    if abs(left - area.left()) <= SNAP_DISTANCE:
        x = area.left() - margin
    elif abs(right - (area.right() + 1)) <= SNAP_DISTANCE:
        x = area.right() + 1 - width + margin
    if abs(top - area.top()) <= SNAP_DISTANCE:
        y = area.top() - margin
    elif abs(bottom - (area.bottom() + 1)) <= SNAP_DISTANCE:
        y = area.bottom() + 1 - height + margin
    return QPoint(x, y)


class DesktopWidget(QWidget):
    """Kablosuz cihazların pilini ve tüm cihazların LED durumunu gösteren widget."""

    openAppRequested = Signal()  # noqa: N815
    visibilityToggled = Signal(bool)  # noqa: N815
    settingsChanged = Signal()  # noqa: N815

    def __init__(self, service: Any, settings: QSettings | None = None) -> None:
        super().__init__(None)
        self._service = service
        self._store = settings if settings is not None else default_settings()
        self._cfg = WidgetSettings.load(self._store)
        self._drag_offset: QPoint | None = None
        self._reapplying = False
        self._shown = False

        self.setWindowTitle("JustLED Widget")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self.setStyleSheet("background: transparent;")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSizeConstraint(QVBoxLayout.SizeConstraint.SetFixedSize)
        self.panel = WidgetPanel(service, self._cfg.size_mode, show_menu=True)
        self.panel.menuRequested.connect(self._show_menu)
        layout.addWidget(self.panel)

        self.setWindowFlags(self._flags_for(self._cfg.pin_mode))
        self.setWindowOpacity(self._cfg.opacity)
        self.adjustSize()
        self._restore_position()

    # --- Özellikler ---------------------------------------------------------
    @property
    def pin_mode(self) -> str:
        return self._cfg.pin_mode

    @property
    def size_mode(self) -> str:
        return self._cfg.size_mode

    @property
    def opacity(self) -> float:
        return self._cfg.opacity

    @property
    def settings_store(self) -> QSettings:
        return self._store

    # --- Ayarlar ------------------------------------------------------------
    @staticmethod
    def _flags_for(pin_mode: str) -> Qt.WindowType:
        flags = Qt.WindowType.FramelessWindowHint | Qt.WindowType.Tool
        if pin_mode == "top":
            return flags | Qt.WindowType.WindowStaysOnTopHint
        return flags | Qt.WindowType.WindowStaysOnBottomHint

    def set_pin_mode(self, mode: str) -> None:
        """'desktop' (diğer pencerelerin altında) veya 'top' (her zaman üstte)."""
        if mode not in PIN_MODES:
            raise ValueError(f"Geçersiz sabitleme modu: {mode!r}")
        if mode == self._cfg.pin_mode:
            return
        self._cfg.pin_mode = mode  # type: ignore[assignment]
        was_visible = self.isVisible()
        pos = self.pos()
        self._reapplying = True
        try:
            self.setWindowFlags(self._flags_for(mode))
            self.move(pos)
            if was_visible:
                self.show()
        finally:
            self._reapplying = False
        self._persist()

    def set_size_mode(self, mode: str) -> None:
        """'wide' veya 'compact' görünüm."""
        mode = "compact" if mode == "compact" else "wide"
        if mode == self._cfg.size_mode:
            return
        self._cfg.size_mode = mode  # type: ignore[assignment]
        self.panel.set_size_mode(mode)
        self.adjustSize()
        self._persist()

    def set_opacity(self, value: float) -> None:
        """Pencere saydamlığı (0.4-1.0)."""
        value = clamp_opacity(value)
        if value == self._cfg.opacity:
            return
        self._cfg.opacity = value
        self.setWindowOpacity(value)
        self._persist()

    def reset_position(self) -> None:
        """Widget'ı birincil ekranın sağ üst köşesine taşır."""
        self.move(self._default_position())
        self._cfg.position = None
        self._persist()

    def _persist(self) -> None:
        self._cfg.save(self._store)
        self.settingsChanged.emit()

    def _default_position(self) -> QPoint:
        screen = QGuiApplication.primaryScreen()
        if screen is None:
            return QPoint(EDGE_GAP, EDGE_GAP)
        area = screen.availableGeometry()
        x = area.right() + 1 - self.width() - EDGE_GAP + SHADOW
        return QPoint(x, area.top() + EDGE_GAP - SHADOW)

    def _restore_position(self) -> None:
        pos = self._cfg.position
        if pos is not None:
            center = QPoint(pos.x() + self.width() // 2, pos.y() + 40)
            if any(s.availableGeometry().contains(center) for s in QGuiApplication.screens()):
                self.move(pos)
                return
        self.move(self._default_position())

    # --- Görünürlük ---------------------------------------------------------
    def setVisible(self, visible: bool) -> None:  # noqa: N802
        super().setVisible(visible)
        if self._reapplying or visible == self._shown:
            return
        self._shown = visible
        self._cfg.visible = visible
        self._cfg.save(self._store)
        self.visibilityToggled.emit(visible)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        # Alt+F4 widget'ı yok etmez, yalnızca gizler.
        event.ignore()
        self.hide()

    # --- Menü ---------------------------------------------------------------
    def build_menu(self) -> QMenu:
        """Başlıktaki menü düğmesinin açtığı menüyü oluşturur."""
        menu = styled_menu(self)
        menu.addAction("Uygulamayı aç", self.openAppRequested.emit)
        menu.addSeparator()

        pin_menu = styled_menu(menu, "Sabitle")
        pin_group = QActionGroup(pin_menu)
        for mode, text in (("desktop", "Masaüstü"), ("top", "Her zaman üstte")):
            action = QAction(text, pin_menu, checkable=True)
            action.setChecked(self._cfg.pin_mode == mode)
            action.triggered.connect(lambda _=False, m=mode: self.set_pin_mode(m))
            pin_group.addAction(action)
            pin_menu.addAction(action)
        menu.addMenu(pin_menu)

        opacity_menu = styled_menu(menu, "Saydamlık")
        opacity_group = QActionGroup(opacity_menu)
        for step in OPACITY_STEPS:
            action = QAction(f"%{step}", opacity_menu, checkable=True)
            action.setChecked(round(self._cfg.opacity * 100) == step)
            action.triggered.connect(lambda _=False, v=step: self.set_opacity(v / 100))
            opacity_group.addAction(action)
            opacity_menu.addAction(action)
        menu.addMenu(opacity_menu)

        compact = self._cfg.size_mode == "compact"
        menu.addAction(
            "Geniş görünüm" if compact else "Kompakt görünüm",
            lambda: self.set_size_mode("wide" if compact else "compact"),
        )
        menu.addSeparator()
        menu.addAction("Gizle", self.hide)
        return menu

    def _show_menu(self, global_pos: QPoint) -> None:
        menu = self.build_menu()
        menu.exec(global_pos)
        menu.deleteLater()

    # --- Sürükleme ve kenara yapışma -------------------------------------------
    def snapped(self, pos: QPoint) -> QPoint:
        """Konumu, bulunduğu ekranın kenarlarına yapıştırılmış haliyle döndürür."""
        center = QPoint(pos.x() + self.width() // 2, pos.y() + self.height() // 2)
        screen = QGuiApplication.screenAt(center) or QGuiApplication.primaryScreen()
        if screen is None:
            return pos
        size = (self.width(), self.height())
        return snap_to_edges(pos, size, screen.availableGeometry(), SHADOW)

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = event.globalPosition().toPoint() - self.frameGeometry().topLeft()
            event.accept()
        else:
            super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_offset is not None and event.buttons() & Qt.MouseButton.LeftButton:
            self.move(self.snapped(event.globalPosition().toPoint() - self._drag_offset))
            event.accept()
        else:
            super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if self._drag_offset is not None and event.button() == Qt.MouseButton.LeftButton:
            self._drag_offset = None
            self._cfg.position = self.pos()
            self._persist()
            event.accept()
        else:
            super().mouseReleaseEvent(event)

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:  # noqa: N802
        self._show_menu(event.globalPos())
