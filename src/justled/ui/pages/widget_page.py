"""Widget sayfası: masaüstü widget'ının canlı önizlemesi ve ayarları."""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import QPointF, QSettings, Qt, Signal
from PySide6.QtGui import QColor, QLinearGradient, QPainter, QPaintEvent, QRadialGradient
from PySide6.QtWidgets import (
    QButtonGroup,
    QFrame,
    QGraphicsOpacityEffect,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QVBoxLayout,
    QWidget,
)

from justled.ui.components import ToggleSwitch
from justled.ui.theme import COLORS
from justled.widget.desktop_widget import DesktopWidget
from justled.widget.panel import WidgetPanel
from justled.widget.settings import WidgetSettings, clamp_opacity, default_settings

PIN_CHOICES: tuple[tuple[str, str], ...] = (("desktop", "Masaüstü"), ("top", "Her zaman üstte"))
SIZE_CHOICES: tuple[tuple[str, str], ...] = (("wide", "Geniş"), ("compact", "Kompakt"))

PAGE_QSS = """
#WSettingTitle {{ font-size: 10pt; font-weight: 600; background: transparent; }}
#WSettingHint {{ color: {text_muted}; font-size: 9pt; background: transparent; }}
#WSectionLabel {{
    color: {text_muted}; font-size: 8pt; font-weight: 700; background: transparent;
}}
#WValue {{ color: {text}; font-weight: 600; background: transparent; min-width: 38px; }}
#Segmented {{
    background: {bg}; border: 1px solid {border}; border-radius: 10px;
}}
#Segmented QPushButton {{
    background: transparent; border: none; border-radius: 7px;
    color: {text_muted}; padding: 6px 14px; font-weight: 600;
}}
#Segmented QPushButton:hover {{ color: {text}; }}
#Segmented QPushButton:checked {{ background: {accent}; color: white; }}
QPushButton#Secondary {{
    background: {surface_alt}; border: 1px solid {border}; border-radius: 8px;
    padding: 7px 16px; font-weight: 600; color: {text};
}}
QPushButton#Secondary:hover {{ border-color: {accent}; }}
QSlider::groove:horizontal {{ height: 6px; background: {bg}; border-radius: 3px; }}
QSlider::sub-page:horizontal {{
    background: qlineargradient(x1:0, y1:0, x2:1, y2:0, stop:0 #5b3fd9, stop:1 {accent});
    border-radius: 3px;
}}
QSlider::handle:horizontal {{
    background: white; border: 3px solid {accent};
    width: 12px; height: 12px; margin: -6px 0; border-radius: 9px;
}}
QScrollArea {{ background: transparent; border: none; }}
#WScrollBody, #WRow {{ background: transparent; }}
#WPreviewCaption {{ color: rgba(255,255,255,170); font-size: 9pt; background: transparent; }}
""".format(**COLORS)


class SegmentedControl(QFrame):
    """Windows 11 tarzı parçalı seçim; seçim değişince changed(str) yayar."""

    changed = Signal(str)

    def __init__(self, choices: tuple[tuple[str, str], ...], parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("Segmented")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(3, 3, 3, 3)
        layout.setSpacing(2)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self.buttons: dict[str, QPushButton] = {}
        for key, text in choices:
            button = QPushButton(text)
            button.setCheckable(True)
            button.setCursor(Qt.CursorShape.PointingHandCursor)
            button.clicked.connect(lambda _=False, k=key: self.changed.emit(k))
            self._group.addButton(button)
            self.buttons[key] = button
            layout.addWidget(button)

    def value(self) -> str:
        for key, button in self.buttons.items():
            if button.isChecked():
                return key
        return ""

    def set_value(self, key: str) -> None:
        """Sinyal yaymadan seçimi değiştirir."""
        if key in self.buttons:
            self.buttons[key].setChecked(True)


class PreviewBackdrop(QWidget):
    """Önizleme için renkli 'duvar kağıdı' zemini."""

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.rect().adjusted(0, 0, -1, -1)
        grad = QLinearGradient(QPointF(rect.topLeft()), QPointF(rect.bottomRight()))
        grad.setColorAt(0.0, QColor("#16244a"))
        grad.setColorAt(0.55, QColor("#3b1d5e"))
        grad.setColorAt(1.0, QColor("#7a2e3f"))
        painter.setPen(QColor(COLORS["border"]))
        painter.setBrush(grad)
        painter.drawRoundedRect(rect, 16, 16)
        for cx, cy, color, radius in (
            (0.18, 0.85, QColor(0, 229, 255, 110), 0.55),
            (0.9, 0.12, QColor(255, 79, 216, 90), 0.5),
        ):
            glow = QRadialGradient(
                QPointF(rect.width() * cx, rect.height() * cy), rect.width() * radius
            )
            glow.setColorAt(0.0, color)
            glow.setColorAt(1.0, QColor(color.red(), color.green(), color.blue(), 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawRoundedRect(rect, 16, 16)
        painter.end()


class WidgetPage(QWidget):
    """Masaüstü widget'ını yöneten ayar sayfası."""

    widgetCreated = Signal(object)  # noqa: N815

    def __init__(
        self,
        service: Any,
        widget: DesktopWidget | None = None,
        parent: QWidget | None = None,
        settings: QSettings | None = None,
    ) -> None:
        super().__init__(parent)
        self.setStyleSheet(PAGE_QSS)
        self._service = service
        self._widget: DesktopWidget | None = None
        self._syncing = False
        if widget is not None:
            self._store = widget.settings_store
        else:
            self._store = settings if settings is not None else default_settings()
        self._cfg = WidgetSettings.load(self._store)

        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        content = QWidget()
        content.setObjectName("WScrollBody")
        scroll.setWidget(content)
        outer.addWidget(scroll)
        root = QVBoxLayout(content)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(6)
        title = QLabel("Widget")
        title.setObjectName("PageTitle")
        subtitle = QLabel(
            "Kablosuz cihazların pil seviyelerini ve tüm ışıkları masaüstünüzden takip edin."
        )
        subtitle.setObjectName("PageSubtitle")
        root.addWidget(title)
        root.addWidget(subtitle)
        root.addSpacing(16)

        body = QHBoxLayout()
        body.setSpacing(20)
        body.addWidget(self._build_preview(), 1, Qt.AlignmentFlag.AlignTop)
        body.addWidget(self._build_settings(), 0, Qt.AlignmentFlag.AlignTop)
        root.addLayout(body, 1)

        if widget is not None:
            self._attach(widget)
        self._sync_controls()
        if widget is None and self._cfg.visible:
            self.set_widget_shown(True)

    # --- Kurulum ------------------------------------------------------------
    def _build_preview(self) -> QWidget:
        backdrop = PreviewBackdrop()
        backdrop.setMinimumWidth(420)
        layout = QVBoxLayout(backdrop)
        layout.setContentsMargins(24, 20, 24, 20)
        caption = QLabel("Canlı önizleme")
        caption.setObjectName("WPreviewCaption")
        layout.addWidget(caption, 0, Qt.AlignmentFlag.AlignLeft)
        self.preview = WidgetPanel(self._service, self._cfg.size_mode, show_menu=False)
        self._preview_effect = QGraphicsOpacityEffect(self.preview)
        self.preview.setGraphicsEffect(self._preview_effect)
        layout.addSpacing(4)
        layout.addWidget(self.preview, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addStretch(1)
        return backdrop

    def _setting_row(self, title: str, hint: str, control: QWidget) -> QWidget:
        row = QWidget()
        row.setObjectName("WRow")
        layout = QHBoxLayout(row)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setSpacing(16)
        text = QVBoxLayout()
        text.setSpacing(2)
        title_label = QLabel(title)
        title_label.setObjectName("WSettingTitle")
        hint_label = QLabel(hint)
        hint_label.setObjectName("WSettingHint")
        hint_label.setWordWrap(True)
        text.addWidget(title_label)
        text.addWidget(hint_label)
        layout.addLayout(text, 1)
        layout.addWidget(control, 0, Qt.AlignmentFlag.AlignVCenter)
        return row

    def _build_settings(self) -> QWidget:
        card = QFrame()
        card.setObjectName("Card")
        card.setFixedWidth(420)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(0)

        section = QLabel("WIDGET AYARLARI")
        section.setObjectName("WSectionLabel")
        layout.addWidget(section)
        layout.addSpacing(4)

        self.visible_toggle = ToggleSwitch()
        self.visible_toggle.toggled.connect(self.set_widget_shown)
        layout.addWidget(
            self._setting_row(
                "Masaüstünde göster",
                "Widget'ı ayrı, çerçevesiz bir pencere olarak açar.",
                self.visible_toggle,
            )
        )

        self.pin_choice = SegmentedControl(PIN_CHOICES)
        self.pin_choice.changed.connect(self._set_pin_mode)
        pin_row = self._stacked_row(
            "Sabitleme",
            "Masaüstünde pencerelerin altında kalır ya da hep üstte durur.",
            self.pin_choice,
        )
        layout.addWidget(pin_row)

        self.size_choice = SegmentedControl(SIZE_CHOICES)
        self.size_choice.changed.connect(self._set_size_mode)
        layout.addWidget(
            self._setting_row(
                "Görünüm",
                "Kompakt mod yalnızca pil halkalarını ve LED noktalarını gösterir.",
                self.size_choice,
            )
        )

        opacity = QWidget()
        opacity.setObjectName("WRow")
        opacity.setMinimumWidth(320)
        opacity_layout = QHBoxLayout(opacity)
        opacity_layout.setContentsMargins(0, 0, 0, 0)
        opacity_layout.setSpacing(10)
        self.opacity_slider = QSlider(Qt.Orientation.Horizontal)
        self.opacity_slider.setRange(40, 100)
        self.opacity_slider.setSingleStep(5)
        self.opacity_slider.setPageStep(10)
        self.opacity_slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.opacity_value = QLabel()
        self.opacity_value.setObjectName("WValue")
        self.opacity_value.setAlignment(Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        self.opacity_slider.valueChanged.connect(self._set_opacity)
        opacity_layout.addWidget(self.opacity_slider, 1)
        opacity_layout.addWidget(self.opacity_value)
        layout.addWidget(self._stacked_row("Saydamlık", "Widget penceresinin opaklığı.", opacity))

        self.reset_button = QPushButton("Konumu sıfırla")
        self.reset_button.setObjectName("Secondary")
        self.reset_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.reset_button.clicked.connect(self.reset_position)
        layout.addWidget(
            self._setting_row(
                "Konum",
                "Widget'ı sürükleyerek taşıyın; ekran kenarlarına yapışır.",
                self.reset_button,
            )
        )
        return card

    def _stacked_row(self, title: str, hint: str, control: QWidget) -> QWidget:
        row = QWidget()
        row.setObjectName("WRow")
        layout = QVBoxLayout(row)
        layout.setContentsMargins(0, 8, 0, 8)
        layout.setSpacing(2)
        title_label = QLabel(title)
        title_label.setObjectName("WSettingTitle")
        hint_label = QLabel(hint)
        hint_label.setObjectName("WSettingHint")
        hint_label.setWordWrap(True)
        layout.addWidget(title_label)
        layout.addWidget(hint_label)
        layout.addSpacing(8)
        layout.addWidget(control, 0, Qt.AlignmentFlag.AlignLeft)
        return row

    # --- Widget yönetimi ----------------------------------------------------
    @property
    def desktop_widget(self) -> DesktopWidget | None:
        return self._widget

    def _attach(self, widget: DesktopWidget) -> None:
        self._widget = widget
        widget.visibilityToggled.connect(self._on_widget_visibility)
        widget.settingsChanged.connect(self._on_widget_settings)
        self._cfg = WidgetSettings.load(self._store)
        self._cfg.visible = widget.isVisible()

    def ensure_widget(self) -> DesktopWidget:
        """Gerekirse gerçek masaüstü widget'ını oluşturur."""
        if self._widget is None:
            widget = DesktopWidget(self._service, self._store)
            widget.openAppRequested.connect(self._raise_app)
            self._attach(widget)
            self.widgetCreated.emit(widget)
        assert self._widget is not None
        return self._widget

    def set_widget_shown(self, shown: bool) -> None:
        """Masaüstü widget'ını gösterir veya gizler."""
        if self._syncing:
            return
        if shown:
            self.ensure_widget().show()
        elif self._widget is not None:
            self._widget.hide()
        self._cfg.visible = shown
        if self._widget is None:
            self._cfg.save(self._store)
        self._sync_controls()

    def reset_position(self) -> None:
        if self._widget is not None:
            self._widget.reset_position()
        else:
            self._cfg.position = None
            self._cfg.save(self._store)

    def _raise_app(self) -> None:
        window = self.window()
        window.showNormal()
        window.raise_()
        window.activateWindow()

    # --- Ayar değişiklikleri ------------------------------------------------
    def _set_pin_mode(self, mode: str) -> None:
        if self._widget is not None:
            self._widget.set_pin_mode(mode)
        else:
            self._cfg.pin_mode = mode  # type: ignore[assignment]
            self._cfg.save(self._store)
        self._sync_controls()

    def _set_size_mode(self, mode: str) -> None:
        if self._widget is not None:
            self._widget.set_size_mode(mode)
        else:
            self._cfg.size_mode = mode  # type: ignore[assignment]
            self._cfg.save(self._store)
        self._sync_controls()

    def _set_opacity(self, percent: int) -> None:
        if self._syncing:
            return
        value = clamp_opacity(percent / 100)
        if self._widget is not None:
            self._widget.set_opacity(value)
        else:
            self._cfg.opacity = value
            self._cfg.save(self._store)
        self._sync_controls()

    def _on_widget_visibility(self, visible: bool) -> None:
        self._cfg.visible = visible
        self._sync_controls()

    def _on_widget_settings(self) -> None:
        self._sync_controls()

    def _sync_controls(self) -> None:
        """Denetimleri ve önizlemeyi geçerli ayarlarla eşler (sinyal döngüsü olmadan)."""
        if self._widget is not None:
            pin, size = self._widget.pin_mode, self._widget.size_mode
            opacity, visible = self._widget.opacity, self._widget.isVisible()
        else:
            pin, size = self._cfg.pin_mode, self._cfg.size_mode
            opacity, visible = self._cfg.opacity, self._cfg.visible
        self._syncing = True
        try:
            self.visible_toggle.setChecked(visible)
            self.opacity_slider.setValue(round(opacity * 100))
        finally:
            self._syncing = False
        self.pin_choice.set_value(pin)
        self.size_choice.set_value(size)
        self.opacity_value.setText(f"%{round(opacity * 100)}")
        self.preview.set_size_mode(size)
        self._preview_effect.setOpacity(opacity)
