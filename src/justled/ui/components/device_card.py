"""Cihaz kartı ve kartları akış düzeninde dizen ızgara."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
    Signal,
)
from PySide6.QtGui import (
    QColor,
    QEnterEvent,
    QFont,
    QFontMetrics,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import (
    QFrame,
    QGraphicsDropShadowEffect,
    QHBoxLayout,
    QLabel,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)

from justled.core import Color, Device, DeviceType
from justled.ui.components._util import icon_font_family, mix, qcolor, theme, vividness
from justled.ui.components.battery import BatteryIndicator
from justled.ui.components.flow_layout import FlowLayout
from justled.ui.components.led_preview import LedStrip

CARD_SIZE = QSize(292, 158)

# Segoe Fluent Icons / MDL2 Assets kod noktaları
DEVICE_GLYPHS: dict[DeviceType, str] = {
    DeviceType.MOTHERBOARD: "\ue950",
    DeviceType.DRAM: "\ue964",
    DeviceType.GPU: "\uf211",
    DeviceType.COOLER: "\ue9ca",
    DeviceType.LEDSTRIP: "\ue781",
    DeviceType.KEYBOARD: "\ue765",
    DeviceType.MOUSE: "\ue962",
    DeviceType.MOUSEMAT: "\ue9a6",
    DeviceType.HEADSET: "\ue95b",
    DeviceType.HEADSET_STAND: "\ue7f6",
    DeviceType.GAMEPAD: "\ue7fc",
    DeviceType.SPEAKER: "\ue7f5",
    DeviceType.LIGHT: "\uea80",
    DeviceType.OTHER: "\ue772",
}

DEVICE_TYPE_NAMES: dict[DeviceType, str] = {
    DeviceType.MOTHERBOARD: "Anakart",
    DeviceType.DRAM: "Bellek",
    DeviceType.GPU: "Ekran kartı",
    DeviceType.COOLER: "Soğutucu",
    DeviceType.LEDSTRIP: "LED şerit",
    DeviceType.KEYBOARD: "Klavye",
    DeviceType.MOUSE: "Fare",
    DeviceType.MOUSEMAT: "Mouse pad",
    DeviceType.HEADSET: "Kulaklık",
    DeviceType.HEADSET_STAND: "Kulaklık standı",
    DeviceType.GAMEPAD: "Oyun kolu",
    DeviceType.SPEAKER: "Hoparlör",
    DeviceType.LIGHT: "Aydınlatma",
    DeviceType.OTHER: "Diğer",
}


class DeviceIcon(QWidget):
    """Cihazın baskın rengiyle tonlanmış yuvarlak köşeli simge rozeti."""

    def __init__(self, size: int = 44, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setFixedSize(size, size)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._type = DeviceType.OTHER
        self._tint: Color | None = None

    def set_device(self, device_type: DeviceType, tint: Color | None) -> None:
        self._type = device_type
        self._tint = tint
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        base = theme("surface_alt")
        tint = qcolor(self._tint) if self._tint is not None else theme("text_muted")
        strength = 0.22 if self._tint is not None else 0.05
        grad = QLinearGradient(rect.topLeft(), rect.bottomRight())
        grad.setColorAt(0.0, mix(base, tint, strength + 0.08))
        grad.setColorAt(1.0, mix(base, tint, strength * 0.4))
        painter.setBrush(grad)
        painter.setPen(QPen(mix(theme("border"), tint, strength + 0.1), 1))
        painter.drawRoundedRect(rect, 12, 12)

        glyph_color = mix(theme("text"), tint, 0.35) if self._tint is not None else theme("text")
        painter.setPen(glyph_color)
        family = icon_font_family()
        if family:
            font = QFont(family)
            font.setPixelSize(round(self.height() * 0.46))
            painter.setFont(font)
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, DEVICE_GLYPHS[self._type])
        else:
            font = QFont(self.font())
            font.setPixelSize(round(self.height() * 0.4))
            font.setWeight(QFont.Weight.Bold)
            painter.setFont(font)
            letter = DEVICE_TYPE_NAMES[self._type][:1]
            painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, letter)
        painter.end()


class StatusPill(QWidget):
    """Renkli noktalı küçük durum rozeti."""

    def __init__(self, text: str = "", color_key: str = "success", parent: QWidget | None = None):
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._text = text
        self._key = color_key
        self._font = QFont(self.font())
        self._font.setPixelSize(11)
        self._font.setWeight(QFont.Weight.DemiBold)
        self._refresh()

    @property
    def text(self) -> str:
        return self._text

    def set_status(self, text: str, color_key: str) -> None:
        self._text, self._key = text, color_key
        self._refresh()

    def _refresh(self) -> None:
        width = QFontMetrics(self._font).horizontalAdvance(self._text) + 26
        self.setFixedSize(width, 22)
        self.update()

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        color = theme(self._key)
        rect = QRectF(0.5, 0.5, self.width() - 1, self.height() - 1)
        painter.setPen(QPen(theme(self._key, 70), 1))
        painter.setBrush(theme(self._key, 30))
        painter.drawRoundedRect(rect, rect.height() / 2, rect.height() / 2)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(color)
        painter.drawEllipse(QRectF(9, rect.center().y() - 3, 6, 6))
        painter.setPen(mix(color, theme("text"), 0.35))
        painter.setFont(self._font)
        painter.drawText(rect.adjusted(19, 0, -6, 0), Qt.AlignmentFlag.AlignVCenter, self._text)
        painter.end()


class DeviceCard(QFrame):
    """Tek bir cihazın kartı: simge, ad, LED önizlemesi, pil ve bağlantı durumu."""

    clicked = Signal(str)

    def __init__(self, device: Device, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("DeviceCard")
        self.setFixedSize(CARD_SIZE)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_Hover)
        self.setStyleSheet(
            "#DeviceCard { background: transparent; border: none; }"
            "QLabel { background: transparent; }"
        )
        self._selected = False
        self._hover = 0.0
        self._device = device

        self._shadow = QGraphicsDropShadowEffect(self)
        self._shadow.setOffset(0, 4)
        self._shadow.setBlurRadius(12)
        self._shadow.setColor(QColor(0, 0, 0, 70))
        self.setGraphicsEffect(self._shadow)

        self._anim = QPropertyAnimation(self, b"hoverProgress", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)

        self.icon = DeviceIcon(44, self)
        self.name_label = QLabel(self)
        name_font = QFont(self.font())
        name_font.setPointSizeF(10.5)
        name_font.setWeight(QFont.Weight.DemiBold)
        self.name_label.setFont(name_font)
        self.sub_label = QLabel(self)
        self.sub_label.setObjectName("Muted")
        sub_font = QFont(self.font())
        sub_font.setPointSizeF(8.5)
        self.sub_label.setFont(sub_font)
        self.battery = BatteryIndicator(None, "small", self)
        self.leds = LedStrip(parent=self)
        self.status = StatusPill(parent=self)
        self.wireless_pill = StatusPill("Kablosuz", "accent", self)
        self.count_label = QLabel(self)
        self.count_label.setObjectName("Muted")
        self.count_label.setFont(sub_font)

        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.addStretch(1)
        texts.addWidget(self.name_label)
        texts.addWidget(self.sub_label)
        texts.addStretch(1)

        header = QHBoxLayout()
        header.setSpacing(12)
        header.addWidget(self.icon)
        header.addLayout(texts, 1)
        header.addWidget(self.battery, 0, Qt.AlignmentFlag.AlignVCenter)

        footer = QHBoxLayout()
        footer.setSpacing(6)
        footer.addWidget(self.status)
        footer.addWidget(self.wireless_pill)
        footer.addStretch(1)
        footer.addWidget(self.count_label)

        root = QVBoxLayout(self)
        root.setContentsMargins(16, 14, 16, 14)
        root.setSpacing(10)
        root.addLayout(header)
        root.addWidget(self.leds)
        root.addLayout(footer)

        self.update_device(device)

    # --- Qt Property ---------------------------------------------------
    def _get_hover(self) -> float:
        return self._hover

    def _set_hover(self, value: float) -> None:
        self._hover = value
        self._shadow.setBlurRadius(12 + 18 * value)
        self._shadow.setOffset(0, 4 + 4 * value)
        self._shadow.setColor(QColor(0, 0, 0, 70 + round(60 * value)))
        self.update()

    hoverProgress = Property(float, _get_hover, _set_hover)  # noqa: N815

    # --- API -------------------------------------------------------------
    @property
    def device(self) -> Device:
        return self._device

    @property
    def device_id(self) -> str:
        return self._device.id

    def isSelected(self) -> bool:  # noqa: N802
        return self._selected

    def setSelected(self, selected: bool) -> None:  # noqa: N802
        """Seçili görünümünü açar/kapatır."""
        if selected != self._selected:
            self._selected = selected
            self.update()

    def update_device(self, device: Device) -> None:
        """Kartı yeni cihaz verisiyle tazeler."""
        self._device = device
        off = device.is_off
        tint = None if off or not device.connected else device.primary_color
        if tint is not None and vividness(tint) < 0.15:
            tint = None
        self.icon.set_device(device.type, tint)

        fm = QFontMetrics(self.name_label.font())
        self.name_label.setText(fm.elidedText(device.name, Qt.TextElideMode.ElideRight, 170))
        self.name_label.setToolTip(device.name)
        parts = [p for p in (device.vendor, DEVICE_TYPE_NAMES[device.type]) if p]
        self.sub_label.setText(" · ".join(parts))

        self.leds.set_colors(device.colors, off=off or not device.connected)
        self.battery.setVisible(device.battery is not None)
        if device.battery is not None:
            self.battery.set_battery(device.battery)

        if not device.connected:
            self.status.set_status("Bağlantı yok", "danger")
        elif off:
            self.status.set_status("Kapalı", "text_muted")
        else:
            self.status.set_status("Bağlı", "success")
        self.wireless_pill.setVisible(device.wireless)
        self.count_label.setText(f"{device.led_count} LED")
        self.update()

    # --- Olaylar ---------------------------------------------------------
    def _animate_hover(self, target: float) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._hover)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, event: QEnterEvent) -> None:  # noqa: N802
        self._animate_hover(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event: object) -> None:  # noqa: N802
        self._animate_hover(0.0)
        super().leaveEvent(event)  # type: ignore[arg-type]

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton and self.rect().contains(
            event.position().toPoint()
        ):
            self.clicked.emit(self._device.id)
        super().mouseReleaseEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        rect = QRectF(self.rect()).adjusted(0.5, 0.5, -0.5, -0.5)
        radius = 14.0

        base = mix(theme("surface"), theme("surface_alt"), 0.55 * self._hover)
        if self._selected:
            base = mix(base, theme("accent"), 0.10)
        grad = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        grad.setColorAt(0.0, mix(base, QColor(255, 255, 255), 0.025))
        grad.setColorAt(1.0, base)
        painter.setBrush(grad)

        if self._selected:
            pen = QPen(theme("accent"), 1.6)
        else:
            pen = QPen(mix(theme("border"), theme("accent"), 0.55 * self._hover), 1)
        painter.setPen(pen)
        painter.drawRoundedRect(rect, radius, radius)

        # Cihaz rengiyle üst kenar vurgusu
        device = self._device
        if device.connected and not device.is_off:
            primary = device.primary_color
            line = QLinearGradient(rect.left() + 20, 0, rect.right() - 20, 0)
            line.setColorAt(0.0, qcolor(primary, 0))
            line.setColorAt(0.5, qcolor(primary, 150))
            line.setColorAt(1.0, qcolor(primary, 0))
            painter.setPen(QPen(line, 1.4))
            top = rect.top() + 0.8
            painter.drawLine(QPointF(rect.left() + 24, top), QPointF(rect.right() - 24, top))
        if not device.connected:
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(theme("bg", 90))
            painter.drawRoundedRect(rect, radius, radius)
        painter.end()


class DeviceGrid(QWidget):
    """DeviceCard'ları duyarlı akış düzeninde gösterir; kartları kimliğe göre yeniden kullanır."""

    deviceClicked = Signal(str)  # noqa: N815

    def __init__(self, parent: QWidget | None = None, spacing: int = 16) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self._layout = FlowLayout(self, spacing)
        self._layout.setContentsMargins(6, 6, 6, 12)  # gölge için pay
        self._cards: dict[str, DeviceCard] = {}
        self._selected: str | None = None
        policy = QSizePolicy(QSizePolicy.Policy.Preferred, QSizePolicy.Policy.Preferred)
        policy.setHeightForWidth(True)
        self.setSizePolicy(policy)

    @property
    def cards(self) -> dict[str, DeviceCard]:
        return dict(self._cards)

    @property
    def selected_id(self) -> str | None:
        return self._selected

    def card(self, device_id: str) -> DeviceCard | None:
        return self._cards.get(device_id)

    def set_devices(self, devices: Sequence[Device]) -> None:
        """Kartları cihaz listesine eşitler; var olan kartlar güncellenir."""
        wanted = [d.id for d in devices]
        for device_id in list(self._cards):
            if device_id not in wanted:
                card = self._cards.pop(device_id)
                self._layout.removeWidget(card)
                card.deleteLater()
        while self._layout.count():
            self._layout.takeAt(0)
        for device in devices:
            card = self._cards.get(device.id)
            if card is None:
                card = DeviceCard(device, self)
                card.clicked.connect(self._on_card_clicked)
                self._cards[device.id] = card
            else:
                card.update_device(device)
            card.setSelected(device.id == self._selected)
            self._layout.addWidget(card)
            card.show()
        if self._selected not in self._cards:
            self._selected = None
        self._layout.invalidate()
        self.updateGeometry()

    def set_selected(self, device_id: str | None) -> None:
        """Verilen kartı seçili yapar (diğerlerinin seçimini kaldırır)."""
        self._selected = device_id if device_id in self._cards else None
        for cid, card in self._cards.items():
            card.setSelected(cid == self._selected)

    def _on_card_clicked(self, device_id: str) -> None:
        self.set_selected(device_id)
        self.deviceClicked.emit(device_id)

    def hasHeightForWidth(self) -> bool:  # noqa: N802
        return True

    def heightForWidth(self, width: int) -> int:  # noqa: N802
        return self._layout.heightForWidth(width)

    def sizeHint(self) -> QSize:  # noqa: N802
        width = CARD_SIZE.width() * 3 + self._layout.spacing() * 2 + 12
        return QSize(width, self.heightForWidth(width))
