"""Cihaz LED renklerinin önizlemesi: nokta dizisi veya yumuşak degrade çubuk."""

from __future__ import annotations

from collections.abc import Sequence

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import QLinearGradient, QPainter, QPaintEvent, QRadialGradient
from PySide6.QtWidgets import QSizePolicy, QWidget

from justled.core import Color
from justled.ui.components._util import qcolor, theme, vividness

DOT_LIMIT = 16
_MAX_STOPS = 48


class LedStrip(QWidget):
    """LED renklerini çizer; az LED'de nokta, çok LED'de degrade çubuk kullanır."""

    def __init__(
        self,
        colors: Sequence[Color] = (),
        off: bool = False,
        height: int = 22,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._colors: list[Color] = list(colors)
        self._off = off
        self.setFixedHeight(height)
        self.setMinimumWidth(60)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    @property
    def colors(self) -> list[Color]:
        return list(self._colors)

    @property
    def mode(self) -> str:
        """Çizim modu: 'dots', 'bar' veya 'empty'."""
        if not self._colors:
            return "empty"
        return "dots" if len(self._colors) <= DOT_LIMIT else "bar"

    def set_colors(self, colors: Sequence[Color], off: bool | None = None) -> None:
        """Renkleri (ve isteğe bağlı kapalı durumunu) günceller."""
        self._colors = list(colors)
        if off is not None:
            self._off = off
        self.update()

    def set_off(self, off: bool) -> None:
        self._off = off
        self.update()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(200, self.height())

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if self.mode == "empty":
            self._paint_empty(painter)
        elif self.mode == "dots":
            self._paint_dots(painter)
        else:
            self._paint_bar(painter)
        painter.end()

    # --- Yardımcılar ------------------------------------------------------
    def _paint_empty(self, painter: QPainter) -> None:
        painter.setPen(theme("text_muted"))
        painter.drawText(self.rect(), Qt.AlignmentFlag.AlignVCenter, "LED yok")

    def _glow(self, painter: QPainter, center: QPointF, radius: float, color: Color) -> None:
        strength = vividness(color)
        if self._off or strength < 0.25:
            return
        grad = QRadialGradient(center, radius)
        grad.setColorAt(0.0, qcolor(color, round(150 * strength)))
        grad.setColorAt(0.45, qcolor(color, round(55 * strength)))
        grad.setColorAt(1.0, qcolor(color, 0))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(grad)
        painter.drawEllipse(center, radius, radius)

    def _paint_dots(self, painter: QPainter) -> None:
        count = len(self._colors)
        h = self.height()
        dot = min(h * 0.5, 12.0)
        gap = min(dot * 0.9, max(4.0, (self.width() - count * dot) / max(count, 1)))
        x = dot / 2 + 4
        cy = h / 2
        # Noktaların arkasında silik bir ray
        end = x + (count - 1) * (dot + gap)
        rail = QRectF(x - dot / 2 - 3, cy - dot / 2 - 3, end - x + dot + 6, dot + 6)
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(theme("bg", 140))
        painter.drawRoundedRect(rail, rail.height() / 2, rail.height() / 2)
        for color in self._colors:
            center = QPointF(x, cy)
            self._glow(painter, center, dot * 1.25, color)
            if self._off or color == Color.BLACK:
                painter.setPen(theme("border"))
                painter.setBrush(theme("surface_alt"))
            else:
                painter.setPen(qcolor(Color.WHITE, 40))
                painter.setBrush(qcolor(color))
            painter.drawEllipse(center, dot / 2, dot / 2)
            x += dot + gap

    def _paint_bar(self, painter: QPainter) -> None:
        h = self.height()
        bar_h = min(10.0, h * 0.45)
        rect = QRectF(4, (h - bar_h) / 2, self.width() - 8, bar_h)
        radius = bar_h / 2
        if self._off:
            painter.setPen(theme("border"))
            painter.setBrush(theme("surface_alt"))
            painter.drawRoundedRect(rect, radius, radius)
            return
        step = max(1, len(self._colors) // _MAX_STOPS)
        samples = self._colors[::step]
        gradient = QLinearGradient(rect.topLeft(), rect.topRight())
        last = max(len(samples) - 1, 1)
        for i, color in enumerate(samples):
            gradient.setColorAt(i / last, qcolor(color))
        if len(samples) == 1:
            gradient.setColorAt(1.0, qcolor(samples[0]))

        # Parıltı: aynı degradenin yarı saydam, daha kalın hali
        strength = max(vividness(c) for c in samples)
        if strength >= 0.25:
            glow = QLinearGradient(gradient)
            for i, color in enumerate(samples):
                glow.setColorAt(i / last, qcolor(color, round(70 * strength)))
            if len(samples) == 1:
                glow.setColorAt(1.0, qcolor(samples[0], round(70 * strength)))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(glow)
            g = rect.adjusted(-2, -4, 2, 4)
            painter.drawRoundedRect(g, g.height() / 2, g.height() / 2)

        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(gradient)
        painter.drawRoundedRect(rect, radius, radius)
        # Üst parlaklık şeridi
        shine = QLinearGradient(rect.topLeft(), rect.bottomLeft())
        shine.setColorAt(0.0, qcolor(Color.WHITE, 60))
        shine.setColorAt(0.5, qcolor(Color.WHITE, 0))
        painter.setBrush(shine)
        painter.drawRoundedRect(rect, radius, radius)


ColorPreview = LedStrip
