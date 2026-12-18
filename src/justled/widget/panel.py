"""Widget içeriği: pil ve ışık satırları, hızlı renkler ve özel çizimli cam panel."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable, Sequence
from typing import TYPE_CHECKING, Any

from PySide6.QtCore import QPoint, QPointF, QRectF, QSize, Qt, Signal
from PySide6.QtGui import (
    QColor,
    QEnterEvent,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QPainter,
    QPaintEvent,
    QPen,
    QRadialGradient,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QBoxLayout,
    QHBoxLayout,
    QLabel,
    QLayout,
    QVBoxLayout,
    QWidget,
)

from justled.core import BatteryState, Color, Device
from justled.ui.components import DEVICE_TYPE_NAMES, BatteryIndicator, DeviceIcon, LedStrip
from justled.ui.components._util import icon_font_family, mix, qcolor, theme, vividness
from justled.ui.components.battery import bolt_path
from justled.ui.theme import COLORS

if TYPE_CHECKING:
    from PySide6.QtCore import QEvent

SHADOW = 16
RADIUS = 18
PADDING = 14
WIDE_WIDTH = 324

QUICK_COLORS: tuple[str, ...] = (
    "#ff1744",
    "#ff8c00",
    "#ffd600",
    "#00e676",
    "#00e5ff",
    "#2979ff",
    "#7c5cff",
    "#ffffff",
)

GLYPH_MORE = "\ue712"
GLYPH_POWER = "\ue7e8"

PANEL_QSS = f"""
#WidgetPanel, #WidgetPanel QWidget {{ background: transparent; }}
#WidgetPanel QLabel {{ background: transparent; }}
QLabel#WTitle {{ color: {COLORS["text"]}; font-size: 13px; font-weight: 700; }}
QLabel#WSummary {{ color: {COLORS["text_muted"]}; font-size: 11px; }}
QLabel#WName {{ color: {COLORS["text"]}; font-size: 12px; font-weight: 600; }}
QLabel#WMeta {{ color: {COLORS["text_muted"]}; font-size: 11px; }}
QLabel#WChip {{ color: {COLORS["text_muted"]}; font-size: 10px; }}
QLabel#WEmpty {{ color: {COLORS["text_muted"]}; font-size: 11px; padding: 6px 0; }}
QLabel#WSectionCount {{ color: {COLORS["text_muted"]}; font-size: 10px; }}
"""


def _label(text: str, name: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
    return label


def _tone_css(name: str, color_key: str) -> str:
    return f"QLabel#{name} {{ color: {COLORS[color_key]}; }}"


def battery_status_text(device: Device) -> tuple[str, str]:
    """Pil durumu için (metin, tema renk anahtarı) döndürür."""
    battery = device.battery
    if not device.connected:
        return "Bağlantı yok", "text_muted"
    if battery is None:
        return "Pil yok", "text_muted"
    if battery.state is BatteryState.CHARGING:
        return "Şarj oluyor", "success"
    if battery.state is BatteryState.FULL:
        return "Dolu", "success"
    if battery.is_low:
        return "Düşük pil", "danger"
    if battery.level is None:
        return "Seviye bilinmiyor", "text_muted"
    return f"%{battery.level} kaldı", "text_muted"


def preview_colors(device: Device) -> list[Color]:
    """Dar önizleme için renkler: 6'dan fazla LED'i degrade çubuğa çevirir."""
    colors = device.colors
    if 6 < len(colors) <= 16:
        return [c for c in colors for _ in range(3)]
    return colors


def ambient_color(devices: Sequence[Device]) -> Color | None:
    """Açık cihazlardaki baskın canlı renk (panelin hafif tonu için)."""
    counts: Counter[Color] = Counter()
    for device in devices:
        if device.led_count and not device.is_off and device.connected:
            color = device.primary_color
            if vividness(color) > 0.3:
                counts[color] += 1
    return counts.most_common(1)[0][0] if counts else None


def turkish_upper(text: str) -> str:
    """Türkçe büyük harf dönüşümü (i -> İ, ı -> I)."""
    return text.replace("i", "İ").replace("ı", "I").upper()


# --- Küçük çizim parçaları ---------------------------------------------------
class BoltIcon(QWidget):
    """Şarj simgesi (yeşil şimşek)."""

    def __init__(self, size: int = 12, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(theme("success"))
        painter.drawPath(bolt_path(QPointF(self.width() / 2, self.height() / 2), self.height()))
        painter.end()


class StateDot(QWidget):
    """LED açık/kapalı noktası; açıkken cihaz rengiyle parlar."""

    def __init__(self, size: int = 18, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self._color = Color.BLACK
        self._on = False

    @property
    def is_on(self) -> bool:
        return self._on

    def set_state(self, color: Color, on: bool) -> None:
        self._color, self._on = color, on
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = QPointF(self.width() / 2, self.height() / 2)
        r = self.width() * 0.22
        if self._on:
            strength = max(vividness(self._color), 0.35)
            glow = QRadialGradient(center, self.width() / 2)
            glow.setColorAt(0.0, qcolor(self._color, round(170 * strength)))
            glow.setColorAt(0.5, qcolor(self._color, round(60 * strength)))
            glow.setColorAt(1.0, qcolor(self._color, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawEllipse(center, self.width() / 2, self.height() / 2)
            painter.setBrush(qcolor(self._color))
            painter.setPen(QPen(qcolor(Color.WHITE, 90), 1))
        else:
            painter.setBrush(theme("surface_alt"))
            painter.setPen(QPen(theme("text_muted", 140), 1.2))
        painter.drawEllipse(center, r, r)
        painter.end()


class IconButton(QAbstractButton):
    """Yuvarlak, üzerine gelince belirginleşen simge düğmesi."""

    def __init__(self, glyph: str, tooltip: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._glyph = glyph
        self._hover = False
        self.setToolTip(tooltip)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(26, 26)

    def enterEvent(self, event: QEnterEvent) -> None:  # noqa: N802
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:  # noqa: N802
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        if self._hover or self.isDown():
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(qcolor(Color.WHITE, 30 if self.isDown() else 20))
            painter.drawEllipse(rect)
        painter.setPen(theme("text") if self._hover else theme("text_muted"))
        family = icon_font_family()
        font = QFont(family) if family else QFont(self.font())
        font.setPixelSize(12)
        painter.setFont(font)
        painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, self._glyph if family else "⋯")
        painter.end()


class QuickSwatch(QAbstractButton):
    """Hızlı renk düğmesi; siyah renk 'kapat' düğmesi olarak çizilir."""

    colorChosen = Signal(object)  # noqa: N815

    def __init__(self, color: Color, diameter: int = 20, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._color = color
        self._diameter = diameter
        self._hover = False
        self.setFixedSize(diameter + 10, diameter + 10)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setToolTip("Tümünü kapat" if self.is_off else f"Tümü: {color.to_hex().upper()}")
        self.clicked.connect(lambda: self.colorChosen.emit(self._color))

    @property
    def color(self) -> Color:
        return self._color

    @property
    def is_off(self) -> bool:
        return self._color == Color.BLACK

    def enterEvent(self, event: QEnterEvent) -> None:  # noqa: N802
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: QEvent) -> None:  # noqa: N802
        self._hover = False
        self.update()
        super().leaveEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = QPointF(self.width() / 2, self.height() / 2)
        r = self._diameter / 2 * (1.12 if self._hover else 1.0)
        if self.is_off:
            painter.setBrush(theme("bg"))
            painter.setPen(QPen(theme("text_muted" if not self._hover else "text"), 1.2))
            painter.drawEllipse(center, r, r)
            family = icon_font_family()
            if family:
                font = QFont(family)
                font.setPixelSize(round(self._diameter * 0.5))
                painter.setFont(font)
                painter.drawText(
                    QRectF(center.x() - r, center.y() - r, 2 * r, 2 * r),
                    Qt.AlignmentFlag.AlignCenter,
                    GLYPH_POWER,
                )
            painter.end()
            return
        if self._hover:
            glow = QRadialGradient(center, self.width() / 2)
            glow.setColorAt(0.0, qcolor(self._color, 150))
            glow.setColorAt(1.0, qcolor(self._color, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            painter.drawEllipse(center, self.width() / 2, self.height() / 2)
        grad = QLinearGradient(center.x(), center.y() - r, center.x(), center.y() + r)
        base = qcolor(self._color)
        grad.setColorAt(0.0, mix(base, QColor(255, 255, 255), 0.25))
        grad.setColorAt(1.0, base)
        painter.setBrush(grad)
        painter.setPen(QPen(qcolor(Color.WHITE, 70), 1))
        painter.drawEllipse(center, r, r)
        painter.end()


class SectionHeader(QWidget):
    """Küçük, büyük harfli bölüm başlığı ve sağda sayaç."""

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(4, 0, 4, 0)
        layout.setSpacing(6)
        self._title = QLabel(turkish_upper(title))
        font = QFont(self.font())
        font.setLetterSpacing(QFont.SpacingType.AbsoluteSpacing, 1.4)
        self._title.setFont(font)
        self._title.setStyleSheet(
            f"color: {COLORS['text_muted']}; background: transparent;"
            " font-size: 10px; font-weight: 700;"
        )
        self._count = _label("", "WSectionCount")
        layout.addWidget(self._title)
        layout.addStretch(1)
        layout.addWidget(self._count)

    def set_count(self, text: str) -> None:
        self._count.setText(text)


class Separator(QWidget):
    """Kenarlara doğru solan ince ayraç."""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedHeight(9)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        y = self.height() / 2
        grad = QLinearGradient(0, y, self.width(), y)
        grad.setColorAt(0.0, qcolor(Color.WHITE, 0))
        grad.setColorAt(0.5, qcolor(Color.WHITE, 26))
        grad.setColorAt(1.0, qcolor(Color.WHITE, 0))
        painter.setPen(QPen(grad, 1))
        painter.drawLine(QPointF(0, y), QPointF(self.width(), y))
        painter.end()


# --- Satırlar ---------------------------------------------------------------
class _Row(QWidget):
    """Üzerine gelince hafifçe aydınlanan, isteğe bağlı vurgulu satır tabanı."""

    def __init__(self, device: Device, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._device = device
        self._hover = False
        self._accent: str | None = None

    @property
    def device_id(self) -> str:
        return self._device.id

    @property
    def device(self) -> Device:
        return self._device

    def enterEvent(self, event: QEnterEvent) -> None:  # noqa: N802
        self._hover = True
        self.update()

    def leaveEvent(self, event: QEvent) -> None:  # noqa: N802
        self._hover = False
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        if not self._hover and self._accent is None:
            return
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        if self._accent is not None:
            accent = theme(self._accent)
            grad = QLinearGradient(rect.topLeft(), rect.topRight())
            grad.setColorAt(0.0, qcolor(accent.name(), 48))
            grad.setColorAt(1.0, qcolor(accent.name(), 8))
            painter.setBrush(grad)
            painter.setPen(QPen(qcolor(accent.name(), 70), 1))
        else:
            painter.setBrush(qcolor(Color.WHITE, 12))
            painter.setPen(Qt.PenStyle.NoPen)
        painter.drawRoundedRect(rect, 12, 12)
        painter.end()


class BatteryRow(_Row):
    """Pil satırı: simge, ad, durum ve halka gösterge."""

    def __init__(self, device: Device, parent: QWidget | None = None) -> None:
        super().__init__(device, parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 5, 6, 5)
        layout.setSpacing(10)
        self.icon = DeviceIcon(32)
        self.name = _label("", "WName")
        self.bolt = BoltIcon(11)
        self.status = _label("", "WStatus")
        status_row = QHBoxLayout()
        status_row.setContentsMargins(0, 0, 0, 0)
        status_row.setSpacing(4)
        status_row.addWidget(self.bolt)
        status_row.addWidget(self.status)
        status_row.addStretch(1)
        text = QVBoxLayout()
        text.setContentsMargins(0, 0, 0, 0)
        text.setSpacing(1)
        text.addStretch(1)
        text.addWidget(self.name)
        text.addLayout(status_row)
        text.addStretch(1)
        self.indicator = BatteryIndicator(None, "small")
        layout.addWidget(self.icon)
        layout.addLayout(text, 1)
        layout.addWidget(self.indicator)
        self.update_device(device)

    @property
    def is_low(self) -> bool:
        return self._accent == "danger"

    @property
    def is_charging(self) -> bool:
        return self.bolt.isVisibleTo(self)

    def update_device(self, device: Device) -> None:
        """Satırı yeni cihaz verisiyle günceller (yeniden oluşturmadan)."""
        self._device = device
        battery = device.battery
        tint = device.primary_color if device.led_count and not device.is_off else None
        self.icon.set_device(device.type, tint)
        self.name.setText(_elide(self.name, device.name, 190))
        self.name.setToolTip(f"{device.vendor} {device.name}".strip())
        text, key = battery_status_text(device)
        self.status.setText(text)
        self.status.setStyleSheet(_tone_css("WStatus", key) + "QLabel { font-size: 11px; }")
        self.bolt.setVisible(battery is not None and battery.state is BatteryState.CHARGING)
        self.indicator.set_battery(battery if device.connected else None)
        low = battery is not None and battery.is_low and device.connected
        self._accent = "danger" if low else None
        self.setEnabled(device.connected)
        self.update()


class LightRow(_Row):
    """Işık satırı: simge, ad, LED önizlemesi ve açık/kapalı noktası."""

    def __init__(self, device: Device, parent: QWidget | None = None) -> None:
        super().__init__(device, parent)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(8, 4, 8, 4)
        layout.setSpacing(10)
        self.icon = DeviceIcon(28)
        self.name = _label("", "WName")
        self.meta = _label("", "WMeta")
        text = QVBoxLayout()
        text.setContentsMargins(0, 0, 0, 0)
        text.setSpacing(0)
        text.addWidget(self.name)
        text.addWidget(self.meta)
        self.strip = LedStrip(height=18)
        self.strip.setMinimumWidth(92)
        self.strip.setFixedWidth(92)
        self.strip.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.dot = StateDot(18)
        layout.addWidget(self.icon)
        layout.addLayout(text, 1)
        layout.addWidget(self.strip)
        layout.addWidget(self.dot)
        self.update_device(device)

    @property
    def is_on(self) -> bool:
        return self.dot.is_on

    def update_device(self, device: Device) -> None:
        """Satırı yeni cihaz verisiyle günceller (yeniden oluşturmadan)."""
        self._device = device
        on = device.connected and not device.is_off
        self.icon.set_device(device.type, device.primary_color if on else None)
        self.name.setText(_elide(self.name, device.name, 140))
        self.name.setToolTip(f"{device.vendor} {device.name}".strip())
        state = "bağlantı yok" if not device.connected else ("açık" if on else "kapalı")
        self.meta.setText(f"{device.led_count} LED · {state}")
        self.strip.set_colors(preview_colors(device), off=not on)
        self.dot.set_state(device.primary_color, on)
        self.dot.setToolTip("Açık" if on else "Kapalı")
        self.update()


class BatteryChip(QWidget):
    """Kompakt mod: halka gösterge ve altında kısa ad."""

    def __init__(self, device: Device, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._device = device
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(3)
        self.indicator = BatteryIndicator(None, "small")
        self.name = _label("", "WChip")
        self.name.setAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.name.setFixedWidth(54)
        layout.addWidget(self.indicator, 0, Qt.AlignmentFlag.AlignHCenter)
        layout.addWidget(self.name)
        self.update_device(device)

    @property
    def device_id(self) -> str:
        return self._device.id

    def update_device(self, device: Device) -> None:
        self._device = device
        self.indicator.set_battery(device.battery if device.connected else None)
        short = DEVICE_TYPE_NAMES[device.type]
        self.name.setText(_elide(self.name, short, 54))
        low = device.battery is not None and device.battery.is_low and device.connected
        css = _tone_css("WChip", "danger") if low else ""
        self.name.setStyleSheet(css)
        status, _ = battery_status_text(device)
        self.setToolTip(f"{device.name} — {status}")


class LedChip(StateDot):
    """Kompakt mod: cihaz başına parlayan LED noktası."""

    def __init__(self, device: Device, parent: QWidget | None = None) -> None:
        super().__init__(22, parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents, False)
        self._device = device
        self.update_device(device)

    @property
    def device_id(self) -> str:
        return self._device.id

    def update_device(self, device: Device) -> None:
        self._device = device
        on = device.connected and not device.is_off
        self.set_state(device.primary_color, on)
        self.setToolTip(f"{device.name} — {'açık' if on else 'kapalı'}")


def _elide(label: QLabel, text: str, width: int) -> str:
    return QFontMetrics(label.font()).elidedText(text, Qt.TextElideMode.ElideRight, width)


def sync_rows(
    layout: QBoxLayout,
    rows: dict[str, Any],
    devices: Sequence[Device],
    factory: Callable[[Device], QWidget],
    offset: int = 0,
) -> None:
    """Satırları cihaz kimliğine göre yeniden kullanır; yalnızca farkları uygular."""
    wanted = {device.id for device in devices}
    for device_id in [i for i in rows if i not in wanted]:
        row = rows.pop(device_id)
        layout.removeWidget(row)
        row.deleteLater()
    for index, device in enumerate(devices):
        row = rows.get(device.id)
        if row is None:
            row = factory(device)
            rows[device.id] = row
            layout.insertWidget(offset + index, row)
        else:
            row.update_device(device)
            if layout.indexOf(row) != offset + index:
                layout.removeWidget(row)
                layout.insertWidget(offset + index, row)


# --- Panel ------------------------------------------------------------------
class WidgetPanel(QWidget):
    """Widget'ın görünen yüzü; hem masaüstü penceresinde hem önizlemede kullanılır."""

    menuRequested = Signal(QPoint)  # noqa: N815
    colorApplied = Signal(object)  # noqa: N815

    def __init__(
        self,
        service: Any,
        size_mode: str = "wide",
        show_menu: bool = True,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("WidgetPanel")
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setStyleSheet(PANEL_QSS)
        self._service = service
        self._size_mode = "wide"
        self._ambient: Color | None = None
        self._has_errors = False
        self.battery_rows: dict[str, BatteryRow] = {}
        self.light_rows: dict[str, LightRow] = {}
        self.battery_chips: dict[str, BatteryChip] = {}
        self.led_chips: dict[str, LedChip] = {}

        outer = QVBoxLayout(self)
        m = SHADOW + PADDING
        outer.setContentsMargins(m, SHADOW + 10, m, SHADOW + 12)
        outer.setSpacing(6)
        outer.setSizeConstraint(QLayout.SizeConstraint.SetFixedSize)

        outer.addLayout(self._build_header(show_menu))
        self.wide_body = self._build_wide()
        self.compact_body = self._build_compact()
        outer.addWidget(self.wide_body)
        outer.addWidget(self.compact_body)

        service.devicesChanged.connect(self.set_devices)
        errors = getattr(service, "errorsChanged", None)
        if errors is not None:
            errors.connect(self._on_errors)
        self.set_size_mode(size_mode)
        self.set_devices(service.devices())

    # --- Kurulum ------------------------------------------------------------
    def _build_header(self, show_menu: bool) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setContentsMargins(4, 0, 0, 2)
        header.setSpacing(8)
        self.logo = StateDot(14)
        self.logo.set_state(Color.from_hex(COLORS["accent"]), True)
        self.title = _label("JustLED", "WTitle")
        self.summary = _label("", "WSummary")
        header.addWidget(self.logo)
        header.addWidget(self.title)
        header.addWidget(self.summary)
        header.addStretch(1)
        self.menu_button = IconButton(GLYPH_MORE, "Widget menüsü")
        self.menu_button.clicked.connect(self._request_menu)
        self.menu_button.setVisible(show_menu)
        header.addWidget(self.menu_button)
        return header

    def _build_wide(self) -> QWidget:
        body = QWidget()
        body.setFixedWidth(WIDE_WIDTH)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(2)

        self.battery_header = SectionHeader("Pil")
        layout.addWidget(self.battery_header)
        self.battery_list = QVBoxLayout()
        self.battery_list.setContentsMargins(0, 2, 0, 0)
        self.battery_list.setSpacing(2)
        self.battery_empty = _label("Kablosuz cihaz yok", "WEmpty")
        self.battery_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.battery_list.addWidget(self.battery_empty)
        layout.addLayout(self.battery_list)

        layout.addWidget(Separator())
        self.light_header = SectionHeader("Işıklar")
        layout.addWidget(self.light_header)
        self.light_list = QVBoxLayout()
        self.light_list.setContentsMargins(0, 2, 0, 0)
        self.light_list.setSpacing(0)
        self.light_empty = _label("LED'li cihaz bulunamadı", "WEmpty")
        self.light_empty.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.light_list.addWidget(self.light_empty)
        layout.addLayout(self.light_list)

        layout.addWidget(Separator())
        swatches = QHBoxLayout()
        swatches.setContentsMargins(0, 0, 0, 0)
        swatches.setSpacing(0)
        self.swatches: list[QuickSwatch] = []
        for hex_color in QUICK_COLORS:
            self.swatches.append(QuickSwatch(Color.from_hex(hex_color)))
        self.swatches.append(QuickSwatch(Color.BLACK))
        swatches.addStretch(1)
        for swatch in self.swatches:
            swatch.colorChosen.connect(self._apply_color)
            swatches.addWidget(swatch)
        swatches.addStretch(1)
        layout.addLayout(swatches)
        return body

    def _build_compact(self) -> QWidget:
        body = QWidget()
        body.setMinimumWidth(176)
        layout = QVBoxLayout(body)
        layout.setContentsMargins(0, 2, 0, 0)
        layout.setSpacing(6)
        self.chip_row = QHBoxLayout()
        self.chip_row.setContentsMargins(0, 0, 0, 0)
        self.chip_row.setSpacing(8)
        self.chip_empty = _label("Kablosuz cihaz yok", "WEmpty")
        self.chip_row.addWidget(self.chip_empty)
        self.chip_row.addStretch(1)
        layout.addLayout(self.chip_row)
        layout.addWidget(Separator())
        self.dot_row = QHBoxLayout()
        self.dot_row.setContentsMargins(2, 0, 0, 0)
        self.dot_row.setSpacing(4)
        self.dot_empty = _label("LED yok", "WEmpty")
        self.dot_row.addWidget(self.dot_empty)
        self.dot_row.addStretch(1)
        layout.addLayout(self.dot_row)
        return body

    # --- API ----------------------------------------------------------------
    @property
    def size_mode(self) -> str:
        return self._size_mode

    def set_size_mode(self, mode: str) -> None:
        """'wide' veya 'compact' görünümüne geçer."""
        self._size_mode = "compact" if mode == "compact" else "wide"
        compact = self._size_mode == "compact"
        self.wide_body.setVisible(not compact)
        self.compact_body.setVisible(compact)
        self.summary.setVisible(not compact)
        self.adjustSize()
        self.update()

    def set_devices(self, devices: Sequence[Device]) -> None:
        """Cihaz listesini uygular; mevcut satırlar kimliğe göre güncellenir."""
        devices = list(devices)
        with_battery = [d for d in devices if d.battery is not None]
        with_leds = [d for d in devices if d.led_count > 0]

        sync_rows(self.battery_list, self.battery_rows, with_battery, BatteryRow)
        sync_rows(self.light_list, self.light_rows, with_leds, LightRow)
        sync_rows(self.chip_row, self.battery_chips, with_battery, BatteryChip)
        sync_rows(self.dot_row, self.led_chips, with_leds, LedChip)

        self.battery_empty.setVisible(not with_battery)
        self.chip_empty.setVisible(not with_battery)
        self.light_empty.setVisible(not with_leds)
        self.dot_empty.setVisible(not with_leds)

        low = sum(1 for d in with_battery if d.battery and d.battery.is_low and d.connected)
        self.battery_header.set_count(f"{low} düşük" if low else f"{len(with_battery)} cihaz")
        on = sum(1 for d in with_leds if d.connected and not d.is_off)
        self.light_header.set_count(f"{on}/{len(with_leds)} açık")
        self.summary.setText(f"· {len(devices)} cihaz" if devices else "· cihaz yok")
        self._ambient = ambient_color(devices)
        self.adjustSize()
        self.update()

    # --- Olaylar ------------------------------------------------------------
    def _request_menu(self) -> None:
        pos = self.menu_button.mapToGlobal(QPoint(0, self.menu_button.height() + 4))
        self.menuRequested.emit(pos)

    def _apply_color(self, color: Color) -> None:
        self._service.set_all(color)
        self.colorApplied.emit(color)

    def _on_errors(self, errors: dict) -> None:
        self._has_errors = bool(errors)
        key = "warning" if self._has_errors else "accent"
        self.logo.set_state(Color.from_hex(COLORS[key]), True)
        self.logo.setToolTip("Bazı cihazlarda hata var" if self._has_errors else "")

    def sizeHint(self) -> QSize:  # noqa: N802
        return self.layout().sizeHint()

    def panel_rect(self) -> QRectF:
        """Gölge payı hariç görünen panel dikdörtgeni."""
        return QRectF(self.rect()).adjusted(SHADOW, SHADOW - 4, -SHADOW, -SHADOW - 2)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = self.panel_rect()

        # Yumuşak gölge: dışa doğru solan halkalar
        painter.setBrush(Qt.BrushStyle.NoBrush)
        for i in range(1, SHADOW):
            alpha = round(46 * (1 - i / SHADOW) ** 2.2)
            painter.setPen(QPen(QColor(0, 0, 0, alpha), 1.2))
            ring = rect.adjusted(-i, -i + 3, i, i + 3)
            painter.drawRoundedRect(ring, RADIUS + i, RADIUS + i)

        # Cam benzeri koyu degrade
        grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        grad.setColorAt(0.0, QColor(34, 38, 50, 238))
        grad.setColorAt(1.0, QColor(15, 17, 23, 244))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(grad)
        painter.drawRoundedRect(rect, RADIUS, RADIUS)

        # LED renginden ve vurgu renginden gelen hafif ışıltı
        painter.save()
        painter.setClipRect(rect)
        accent = theme("accent")
        glow = QRadialGradient(QPointF(rect.left() + 30, rect.top()), rect.width() * 0.75)
        glow.setColorAt(0.0, qcolor(accent.name(), 46))
        glow.setColorAt(1.0, qcolor(accent.name(), 0))
        painter.setBrush(glow)
        painter.drawRoundedRect(rect, RADIUS, RADIUS)
        if self._ambient is not None:
            amb = QRadialGradient(QPointF(rect.right(), rect.bottom()), rect.width() * 0.8)
            amb.setColorAt(0.0, qcolor(self._ambient, 40))
            amb.setColorAt(1.0, qcolor(self._ambient, 0))
            painter.setBrush(amb)
            painter.drawRoundedRect(rect, RADIUS, RADIUS)
        painter.restore()

        # Kenarlık: üstte parlak, altta silik
        border = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        border.setColorAt(0.0, QColor(255, 255, 255, 46))
        border.setColorAt(1.0, QColor(255, 255, 255, 12))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(border, 1))
        painter.drawRoundedRect(rect.adjusted(0.5, 0.5, -0.5, -0.5), RADIUS, RADIUS)
        painter.end()
