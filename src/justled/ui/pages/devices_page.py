"""Cihazlar sayfası: cihaz ızgarası ve sağda renk/detay paneli."""

from __future__ import annotations

import colorsys

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QLinearGradient, QMouseEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import (
    QComboBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from justled.core import BatteryState, Color, Device
from justled.ui.components import (
    DEVICE_TYPE_NAMES,
    BatteryIndicator,
    ColorPalette,
    DeviceGrid,
    DeviceIcon,
    HueSlider,
    LedStrip,
    ToggleSwitch,
)
from justled.ui.components._util import qcolor, theme
from justled.ui.device_service import DeviceService
from justled.ui.theme import COLORS

PANEL_WIDTH = 336
OPENRGB = "openrgb"
# Panel genişliğine sığan hazır renkler (özel renk düğmesi ayrıca eklenir)
PANEL_PRESETS = ("#ff1744", "#ff8c00", "#00e676", "#00e5ff", "#2979ff", "#a855f7", "#ffffff")

BATTERY_STATE_TEXT: dict[BatteryState, str] = {
    BatteryState.CHARGING: "Şarj oluyor",
    BatteryState.FULL: "Tam dolu",
    BatteryState.DISCHARGING: "Pil ile çalışıyor",
    BatteryState.UNKNOWN: "Durum bilinmiyor",
}

OPENRGB_HELP = (
    "<b>OpenRGB'ye bağlanılamadı.</b> OpenRGB'yi açın, <i>SDK Server</i> sekmesinde "
    "<i>Start Server</i>'a tıklayın (varsayılan port 6742) ve tekrar deneyin."
)

PAGE_QSS = """
#PanelTitle {{ font-size: 13pt; font-weight: 700; background: transparent; }}
#PanelMeta {{ color: {text_muted}; background: transparent; }}
#SectionLabel {{
    color: {text_muted}; font-size: 8pt; font-weight: 700;
    letter-spacing: 1px; background: transparent;
}}
#StatValue {{ font-size: 12pt; font-weight: 700; background: transparent; }}
#StatLabel {{ color: {text_muted}; font-size: 8pt; background: transparent; }}
#SyncTitle {{ font-weight: 600; background: transparent; }}
#Divider {{ background: {border}; border: none; }}
#Panel {{
    background: {surface}; border: 1px solid {border}; border-radius: 14px;
}}
#Panel QWidget#PanelBody, #Panel QScrollArea, #Panel QLabel {{ background: transparent; }}
#EmptyTitle {{ font-size: 14pt; font-weight: 700; background: transparent; }}
#EmptyGlyph {{
    font-family: "Segoe Fluent Icons", "Segoe MDL2 Assets"; font-size: 30pt;
    color: {accent}; background: transparent;
}}
#Banner {{
    background: rgba(245, 165, 36, 0.10); border: 1px solid rgba(245, 165, 36, 0.45);
    border-radius: 10px;
}}
#Banner QLabel {{ background: transparent; }}
#BannerIcon {{
    font-family: "Segoe Fluent Icons", "Segoe MDL2 Assets"; font-size: 14pt;
    color: {warning};
}}
QPushButton#Secondary {{
    background: {surface_alt}; color: {text}; border: 1px solid {border};
    border-radius: 8px; padding: 7px 16px; font-weight: 600;
}}
QPushButton#Secondary:hover {{ border-color: {accent}; background: #252a35; }}
QPushButton#Secondary:pressed {{ background: {border}; }}
QPushButton#Secondary:disabled {{ color: {text_muted}; }}
QPushButton#BannerClose {{
    background: transparent; border: none; color: {text_muted};
    font-family: "Segoe Fluent Icons", "Segoe MDL2 Assets"; font-size: 9pt;
    padding: 6px; border-radius: 6px;
}}
QPushButton#BannerClose:hover {{ background: rgba(255, 255, 255, 0.08); color: {text}; }}
QComboBox {{
    background: {surface_alt}; border: 1px solid {border}; border-radius: 8px;
    padding: 7px 12px; min-height: 18px;
}}
QComboBox:hover {{ border-color: {accent}; }}
QComboBox:disabled {{ color: {text_muted}; }}
QComboBox::drop-down {{ border: none; width: 28px; }}
QComboBox QAbstractItemView {{
    background: {surface_alt}; border: 1px solid {border}; border-radius: 8px;
    selection-background-color: {accent}; outline: none; padding: 4px;
}}
QScrollArea#GridScroll, QScrollArea#GridScroll > QWidget > QWidget {{
    background: transparent; border: none;
}}
""".format(**COLORS)


def _hue_of(color: Color) -> float:
    h, _s, _v = colorsys.rgb_to_hsv(color.r / 255, color.g / 255, color.b / 255)
    return h * 360.0


def _section(text: str) -> QLabel:
    return QLabel(text.upper(), objectName="SectionLabel")


def _divider() -> QFrame:
    line = QFrame(objectName="Divider")
    line.setFixedHeight(1)
    return line


class BrightnessSlider(QSlider):
    """Siyahtan seçili renge degradeli parlaklık kaydırıcısı (0-100)."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(Qt.Orientation.Horizontal, parent)
        self.setRange(0, 100)
        self.setValue(100)
        self.setFixedHeight(24)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._tint = Color.WHITE

    def set_tint(self, color: Color) -> None:
        self._tint = color
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(200, 24)

    def _track(self) -> QRectF:
        pad = self.height() / 2
        return QRectF(pad, (self.height() - 10) / 2, self.width() - 2 * pad, 10)

    def _set_from_x(self, x: float) -> None:
        track = self._track()
        ratio = (x - track.left()) / max(track.width(), 1)
        self.setValue(round(max(0.0, min(1.0, ratio)) * 100))

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.setFocus()
            self._set_from_x(event.position().x())

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.buttons() & Qt.MouseButton.LeftButton:
            self._set_from_x(event.position().x())

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        event.accept()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = self._track()
        enabled = self.isEnabled()
        tint = self._tint if enabled else Color.from_hex(COLORS["text_muted"])
        grad = QLinearGradient(track.topLeft(), track.topRight())
        grad.setColorAt(0, qcolor(Color.BLACK))
        grad.setColorAt(1, qcolor(tint))
        painter.setPen(QPen(theme("border"), 1))
        painter.setBrush(grad)
        painter.drawRoundedRect(track, track.height() / 2, track.height() / 2)

        x = track.left() + self.value() / 100 * track.width()
        center = QPointF(x, self.height() / 2)
        r = self.height() / 2 - 3
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(qcolor(Color.BLACK, 90))
        painter.drawEllipse(center + QPointF(0, 1.2), r + 0.5, r + 0.5)
        painter.setBrush(qcolor(Color.WHITE))
        painter.drawEllipse(center, r, r)
        painter.setBrush(qcolor(tint.scaled(self.value() / 100)))
        painter.drawEllipse(center, r - 3.5, r - 3.5)
        if self.hasFocus():
            painter.setPen(QPen(theme("accent"), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(center, r + 2.5, r + 2.5)
        painter.end()


class _Stat(QWidget):
    """Küçük değer + etiket ikilisi."""

    def __init__(self, label: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        self.value = QLabel("–", objectName="StatValue")
        layout.addWidget(self.value)
        layout.addWidget(QLabel(label, objectName="StatLabel"))


class DevicesPage(QWidget):
    """Tüm cihazların listesi ve seçili cihazın renk kontrolleri."""

    def __init__(self, service: DeviceService, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.service = service
        self._selected: str | None = None
        self._base_color: Color | None = None
        self._zone_names: tuple[str, ...] | None = None
        self._dismissed_error: str | None = None
        self.setStyleSheet(PAGE_QSS)

        root = QHBoxLayout(self)
        root.setContentsMargins(32, 28, 32, 28)
        root.setSpacing(24)
        root.addLayout(self._build_main(), 1)
        root.addWidget(self._build_panel())

        service.devicesChanged.connect(self._on_devices)
        service.errorsChanged.connect(self._on_errors)
        service.busyChanged.connect(self._on_busy)
        self._on_devices(service.devices())
        self._on_errors(service.errors())
        self._on_busy(service.is_busy())

    # --- Kurulum -------------------------------------------------------
    def _build_main(self) -> QVBoxLayout:
        layout = QVBoxLayout()
        layout.setSpacing(16)

        header = QHBoxLayout()
        header.setSpacing(16)
        titles = QVBoxLayout()
        titles.setSpacing(4)
        titles.addWidget(QLabel("Cihazlar", objectName="PageTitle"))
        self.subtitle = QLabel(objectName="PageSubtitle")
        titles.addWidget(self.subtitle)
        header.addLayout(titles, 1)
        self.refresh_button = QPushButton("Yenile", objectName="Secondary")
        self.refresh_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.refresh_button.clicked.connect(self.service.refresh)
        header.addWidget(self.refresh_button, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(header)

        layout.addWidget(self._build_banner())

        self.grid = DeviceGrid()
        self.grid.deviceClicked.connect(self.select_device)
        self.scroll = QScrollArea(objectName="GridScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setFrameShape(QFrame.Shape.NoFrame)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.scroll.setWidget(self.grid)

        self.content = QStackedWidget()
        self.content.addWidget(self.scroll)
        self.content.addWidget(self._build_empty())
        layout.addWidget(self.content, 1)
        return layout

    def _build_banner(self) -> QFrame:
        self.banner = QFrame(objectName="Banner")
        row = QHBoxLayout(self.banner)
        row.setContentsMargins(16, 12, 8, 12)
        row.setSpacing(12)
        row.addWidget(QLabel("\ue7ba", objectName="BannerIcon"), 0, Qt.AlignmentFlag.AlignTop)
        self.banner_text = QLabel(OPENRGB_HELP)
        self.banner_text.setWordWrap(True)
        self.banner_text.setTextFormat(Qt.TextFormat.RichText)
        row.addWidget(self.banner_text, 1)
        self.retry_button = QPushButton("Tekrar dene", objectName="Secondary")
        self.retry_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.retry_button.clicked.connect(self.service.reconnect)
        row.addWidget(self.retry_button, 0, Qt.AlignmentFlag.AlignVCenter)
        close = QPushButton("\ue711", objectName="BannerClose")
        close.setToolTip("Kapat")
        close.setCursor(Qt.CursorShape.PointingHandCursor)
        close.clicked.connect(self._dismiss_banner)
        row.addWidget(close, 0, Qt.AlignmentFlag.AlignTop)
        self.banner.hide()
        return self.banner

    def _build_empty(self) -> QFrame:
        card = QFrame(objectName="Card")
        layout = QVBoxLayout(card)
        layout.setContentsMargins(32, 48, 32, 48)
        layout.setSpacing(8)
        layout.addStretch(1)
        for widget in (
            QLabel("\ue7f4", objectName="EmptyGlyph"),
            QLabel("Henüz cihaz bulunamadı", objectName="EmptyTitle"),
            QLabel(
                "OpenRGB'yi SDK Server açık şekilde çalıştırın ya da örnek cihazlarla "
                "denemek için uygulamayı <nobr><b>--demo</b></nobr> ile başlatın.",
                objectName="Muted",
            ),
        ):
            widget.setAlignment(Qt.AlignmentFlag.AlignCenter)
            widget.setWordWrap(True)
            layout.addWidget(widget)
        layout.addStretch(1)
        return card

    def _build_panel(self) -> QFrame:
        panel = QFrame(objectName="Panel")
        panel.setFixedWidth(PANEL_WIDTH)
        outer = QVBoxLayout(panel)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.viewport().setAutoFillBackground(False)
        outer.addWidget(scroll)

        body = QWidget(objectName="PanelBody")
        scroll.setWidget(body)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)

        # Senkron modu
        sync_row = QHBoxLayout()
        sync_row.setSpacing(12)
        sync_texts = QVBoxLayout()
        sync_texts.setSpacing(2)
        sync_texts.addWidget(QLabel("Tümünü senkronla", objectName="SyncTitle"))
        sync_texts.addWidget(QLabel("Renk tüm cihazlara uygulanır", objectName="StatLabel"))
        sync_row.addLayout(sync_texts, 1)
        self.sync_toggle = ToggleSwitch()
        self.sync_toggle.setCursor(Qt.CursorShape.PointingHandCursor)
        self.sync_toggle.toggled.connect(self._on_sync_toggled)
        sync_row.addWidget(self.sync_toggle, 0, Qt.AlignmentFlag.AlignVCenter)
        layout.addLayout(sync_row)
        layout.addWidget(_divider())

        # Başlık
        head = QHBoxLayout()
        head.setSpacing(12)
        self.icon = DeviceIcon(44)
        head.addWidget(self.icon, 0, Qt.AlignmentFlag.AlignTop)
        names = QVBoxLayout()
        names.setSpacing(2)
        self.panel_title = QLabel(objectName="PanelTitle")
        self.panel_title.setWordWrap(True)
        self.panel_meta = QLabel(objectName="PanelMeta")
        self.panel_meta.setWordWrap(True)
        names.addWidget(self.panel_title)
        names.addWidget(self.panel_meta)
        head.addLayout(names, 1)
        layout.addLayout(head)

        # Detaylar
        self.details = QWidget()
        self.details.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        details = QVBoxLayout(self.details)
        details.setContentsMargins(0, 0, 0, 0)
        details.setSpacing(16)
        stats = QHBoxLayout()
        stats.setSpacing(16)
        self.battery = BatteryIndicator(size="large")
        stats.addWidget(self.battery)
        stat_col = QVBoxLayout()
        stat_col.setSpacing(8)
        self.stat_leds = _Stat("LED")
        self.stat_zones = _Stat("Bölge")
        self.stat_power = _Stat("Durum")
        for stat in (self.stat_leds, self.stat_zones, self.stat_power):
            stat_col.addWidget(stat)
        stats.addLayout(stat_col, 1)
        details.addLayout(stats)
        self.led_strip = LedStrip(height=22)
        details.addWidget(self.led_strip)
        details.addWidget(_section("Bölge"))
        self.zone_combo = QComboBox()
        self.zone_combo.setCursor(Qt.CursorShape.PointingHandCursor)
        details.addWidget(self.zone_combo)
        layout.addWidget(self.details)

        # Renk kontrolleri
        self.controls = QWidget()
        self.controls.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        controls = QVBoxLayout(self.controls)
        controls.setContentsMargins(0, 0, 0, 0)
        controls.setSpacing(12)
        controls.addWidget(_section("Renk"))
        self.palette = ColorPalette([Color.from_hex(h) for h in PANEL_PRESETS], diameter=24)
        self.palette.colorChosen.connect(self._on_color_chosen)
        controls.addWidget(self.palette)
        self.hue = HueSlider()
        self.hue.colorChanged.connect(self._on_color_chosen)
        controls.addWidget(self.hue)
        controls.addSpacing(4)
        bright_head = QHBoxLayout()
        bright_head.addWidget(_section("Parlaklık"))
        bright_head.addStretch(1)
        self.brightness_label = QLabel("100%", objectName="StatLabel")
        bright_head.addWidget(self.brightness_label)
        controls.addLayout(bright_head)
        self.brightness = BrightnessSlider()
        self.brightness.setCursor(Qt.CursorShape.PointingHandCursor)
        self.brightness.valueChanged.connect(self._on_brightness)
        controls.addWidget(self.brightness)
        layout.addWidget(self.controls)

        self.hint = QLabel(objectName="Muted")
        self.hint.setWordWrap(True)
        layout.addWidget(self.hint)
        layout.addStretch(1)
        self._update_panel()
        return panel

    # --- Durum ---------------------------------------------------------
    @property
    def selected_id(self) -> str | None:
        return self._selected

    @property
    def sync_enabled(self) -> bool:
        return self.sync_toggle.isChecked()

    def selected_zone(self) -> int | None:
        """Seçili bölge indeksi; 'Tüm bölgeler' için None."""
        data = self.zone_combo.currentData()
        return data if isinstance(data, int) else None

    def select_device(self, device_id: str | None) -> None:
        """Cihazı seçer, paneli doldurur ve renk kontrollerini eşitler."""
        device = self.service.device(device_id) if device_id else None
        self._selected = device.id if device else None
        self.grid.set_selected(self._selected)
        self._zone_names = None
        if device is not None and device.zones:
            self._sync_controls_to(device.primary_color)
        self._update_panel()

    # --- Sinyaller -----------------------------------------------------
    def _on_devices(self, devices: list[Device]) -> None:
        self.grid.set_devices(devices)
        if self._selected and self.service.device(self._selected) is None:
            self._selected = None
        self.grid.set_selected(self._selected)
        self.content.setCurrentIndex(0 if devices else 1)
        wireless = sum(1 for d in devices if d.wireless or d.battery is not None)
        if devices:
            text = f"{len(devices)} cihaz bağlı"
            if wireless:
                text += f" · {wireless} kablosuz"
        else:
            text = "Bağlı cihaz yok"
        self.subtitle.setText(text)
        self._update_panel()

    def _on_errors(self, errors: dict[str, str]) -> None:
        message = errors.get(OPENRGB)
        if message is None:
            self._dismissed_error = None
            self.banner.hide()
            return
        self.banner.setToolTip(message)
        self.banner.setVisible(message != self._dismissed_error)

    def _on_busy(self, busy: bool) -> None:
        self.refresh_button.setEnabled(not busy)
        self.refresh_button.setText("Yenileniyor…" if busy else "Yenile")
        self.retry_button.setEnabled(not busy)

    def _dismiss_banner(self) -> None:
        self._dismissed_error = self.service.errors().get(OPENRGB)
        self.banner.hide()

    def _on_sync_toggled(self, _checked: bool) -> None:
        self._update_panel()

    def _on_color_chosen(self, color: Color) -> None:
        self._base_color = color
        self.brightness.set_tint(color)
        self._apply(color)

    def _on_brightness(self, value: int) -> None:
        self.brightness_label.setText(f"{value}%")
        if self._base_color is not None:
            self._apply(self._base_color)

    def _apply(self, color: Color) -> None:
        """Rengi parlaklıkla ölçekleyip seçili hedefe gönderir."""
        final = color.scaled(self.brightness.value() / 100)
        if self.sync_enabled:
            self.service.set_all(final)
        elif self._selected is not None:
            self.service.set_color(self._selected, final, self.selected_zone())

    def _sync_controls_to(self, color: Color) -> None:
        self._base_color = color
        self.brightness.set_tint(color)
        self.palette.select(color)
        self.hue.set_hue(_hue_of(color))
        self.brightness.blockSignals(True)
        self.brightness.setValue(100)
        self.brightness.blockSignals(False)
        self.brightness_label.setText("100%")

    # --- Panel ---------------------------------------------------------
    def _update_panel(self) -> None:
        device = self.service.device(self._selected) if self._selected else None
        if self.sync_enabled:
            count = len(self.service.devices())
            self.icon.setVisible(False)
            self.panel_title.setText("Tüm cihazlar")
            self.panel_meta.setText(f"{count} cihaz aynı anda boyanır")
            self.details.hide()
            self.controls.setEnabled(count > 0)
            self.controls.show()
            self.hint.hide()
            return

        if device is None:
            self.icon.setVisible(False)
            self.panel_title.setText("Cihaz seçin")
            self.panel_meta.setText("Ayrıntıları ve renk ayarlarını görmek için bir karta tıklayın")
            self.details.hide()
            self.controls.hide()
            self.hint.hide()
            return

        self.icon.setVisible(True)
        self.icon.set_device(device.type, None if device.is_off else device.primary_color)
        self.panel_title.setText(device.name)
        meta = [p for p in (device.vendor, DEVICE_TYPE_NAMES[device.type]) if p]
        if device.wireless:
            meta.append("Kablosuz")
        self.panel_meta.setText(" · ".join(meta))
        self.details.show()

        self.battery.setVisible(device.battery is not None)
        self.stat_power.setVisible(device.battery is not None)
        if device.battery is not None and device.battery != self.battery.battery:
            self.battery.set_battery(device.battery)
            self.stat_power.value.setText(BATTERY_STATE_TEXT[device.battery.state])
        self.stat_leds.value.setText(str(device.led_count))
        self.stat_zones.value.setText(str(len(device.zones)))
        self.led_strip.setVisible(bool(device.zones))
        self.led_strip.set_colors(device.colors, off=device.is_off)
        self._fill_zones(device)

        has_leds = device.led_count > 0
        self.controls.setVisible(has_leds)
        self.controls.setEnabled(has_leds)
        self.hint.setVisible(not has_leds)
        self.hint.setText("Bu cihazda kontrol edilebilir LED yok; yalnızca pil durumu izlenir.")

    def _fill_zones(self, device: Device) -> None:
        names = tuple(zone.name for zone in device.zones)
        if names == self._zone_names:
            return
        self._zone_names = names
        self.zone_combo.blockSignals(True)
        self.zone_combo.clear()
        self.zone_combo.addItem("Tüm bölgeler", None)
        for index, zone in enumerate(device.zones):
            self.zone_combo.addItem(f"{zone.name}  ·  {zone.led_count} LED", index)
        self.zone_combo.setCurrentIndex(0)
        self.zone_combo.setEnabled(len(device.zones) > 1)
        self.zone_combo.blockSignals(False)
