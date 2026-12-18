"""Halka biçimli, animasyonlu pil göstergesi."""

from __future__ import annotations

from typing import Literal

from PySide6.QtCore import (
    Property,
    QEasingCurve,
    QPointF,
    QPropertyAnimation,
    QRectF,
    QSize,
    Qt,
)
from PySide6.QtGui import QFont, QPainter, QPainterPath, QPaintEvent, QPen
from PySide6.QtWidgets import QSizePolicy, QWidget

from justled.core import Battery, BatteryState
from justled.ui.components._util import mix, theme

BatterySize = Literal["small", "large"]

_SIZES: dict[str, tuple[int, float]] = {"small": (46, 4.0), "large": (96, 8.0)}


def battery_color_key(level: int | None) -> str:
    """Seviyeye göre tema renk anahtarı: >50 success, 21-50 warning, <=20 danger."""
    if level is None:
        return "text_muted"
    if level > 50:
        return "success"
    if level > 20:
        return "warning"
    return "danger"


def bolt_path(center: QPointF, height: float) -> QPainterPath:
    """Şimşek (şarj) simgesi yolu."""
    w = height * 0.62
    x, y = center.x() - w / 2, center.y() - height / 2
    pts = [
        (0.62, 0.0),
        (0.0, 0.58),
        (0.44, 0.58),
        (0.32, 1.0),
        (1.0, 0.38),
        (0.55, 0.38),
        (0.70, 0.0),
    ]
    path = QPainterPath(QPointF(x + pts[0][0] * w, y + pts[0][1] * height))
    for px, py in pts[1:]:
        path.lineTo(x + px * w, y + py * height)
    path.closeSubpath()
    return path


class BatteryIndicator(QWidget):
    """Pil seviyesini renkli bir yay ve ortada yüzde ile gösterir."""

    def __init__(
        self,
        battery: Battery | None = None,
        size: BatterySize = "small",
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._diameter, self._thickness = _SIZES[size]
        self._size_name = size
        self._battery: Battery | None = None
        self._display = 0.0
        self._anim = QPropertyAnimation(self, b"displayLevel", self)
        self._anim.setDuration(650)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.setFixedSize(self._diameter, self._diameter)
        self.setSizePolicy(QSizePolicy.Policy.Fixed, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.set_battery(battery, animate=False)

    # --- Qt Property ---------------------------------------------------
    def _get_display(self) -> float:
        return self._display

    def _set_display(self, value: float) -> None:
        self._display = value
        self.update()

    displayLevel = Property(float, _get_display, _set_display)  # noqa: N815

    # --- API -------------------------------------------------------------
    @property
    def battery(self) -> Battery | None:
        return self._battery

    @property
    def level(self) -> int | None:
        return self._battery.level if self._battery else None

    def color_key(self) -> str:
        """Geçerli seviyeye karşılık gelen tema rengi anahtarı."""
        return battery_color_key(self.level)

    def set_battery(self, battery: Battery | None, animate: bool = True) -> None:
        """Pil bilgisini günceller; seviye değişimi animasyonludur."""
        self._battery = battery
        target = float(battery.level) if battery and battery.level is not None else 0.0
        self._anim.stop()
        if animate and self.isVisible():
            self._anim.setStartValue(self._display)
            self._anim.setEndValue(target)
            self._anim.start()
        else:
            self._set_display(target)
        level = self.level
        tip = "Pil: bilinmiyor" if level is None else f"Pil: %{level}"
        if battery and battery.state is BatteryState.CHARGING:
            tip += " (şarj oluyor)"
        elif battery and battery.state is BatteryState.FULL:
            tip += " (dolu)"
        self.setToolTip(tip)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self._diameter, self._diameter)

    # --- Çizim -----------------------------------------------------------
    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        t = self._thickness
        rect = QRectF(t / 2 + 1, t / 2 + 1, self.width() - t - 2, self.height() - t - 2)

        level = self.level
        arc_color = theme(self.color_key())

        # Hafif renkli iç dolgu
        painter.setPen(Qt.PenStyle.NoPen)
        fill = theme("surface_alt")
        if level is not None:
            fill = mix(fill, arc_color, 0.08)
        painter.setBrush(fill)
        painter.drawEllipse(rect.adjusted(t / 2, t / 2, -t / 2, -t / 2))

        # İz
        track = QPen(theme("border"), t, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
        painter.setPen(track)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawEllipse(rect)

        # Değer yayı
        if level is not None and self._display > 0.3:
            glow = QPen(theme(self.color_key(), 55), t * 2.0)
            glow.setCapStyle(Qt.PenCapStyle.RoundCap)
            span = round(-self._display / 100 * 360 * 16)
            if self._size_name == "large":
                painter.setPen(glow)
                painter.drawArc(rect, 90 * 16, span)
            pen = QPen(arc_color, t, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            painter.drawArc(rect, 90 * 16, span)

        # Metin
        charging = self._battery is not None and self._battery.state is BatteryState.CHARGING
        large = self._size_name == "large"
        font = QFont(self.font())
        font.setWeight(QFont.Weight.DemiBold if level is not None else QFont.Weight.Normal)
        font.setPixelSize(round(self._diameter * (0.22 if large else 0.27)))
        painter.setFont(font)
        painter.setPen(theme("text") if level is not None else theme("text_muted"))
        text = "—" if level is None else f"{round(self._display)}"
        text_rect = QRectF(rect)
        if charging:
            text_rect.translate(0, -self._diameter * (0.08 if large else 0.07))
        if large and level is not None:
            text = f"{text}%"
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignCenter, text)

        if charging:
            h = self._diameter * (0.18 if large else 0.24)
            center = QPointF(rect.center().x(), rect.center().y() + self._diameter * 0.2)
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(theme("warning"))
            painter.drawPath(bolt_path(center, h))
        painter.end()
