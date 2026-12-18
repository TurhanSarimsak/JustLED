"""Windows 11 tarzı animasyonlu açma/kapama anahtarı."""

from __future__ import annotations

from PySide6.QtCore import Property, QEasingCurve, QPointF, QPropertyAnimation, QRectF, QSize, Qt
from PySide6.QtGui import QEnterEvent, QPainter, QPaintEvent, QPen
from PySide6.QtWidgets import QAbstractButton, QWidget

from justled.ui.components._util import mix, theme


class ToggleSwitch(QAbstractButton):
    """Kayan topuzlu anahtar; durum değişince toggled(bool) yayar."""

    def __init__(self, checked: bool = False, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setCheckable(True)
        self.setChecked(checked)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(44, 24)
        self._position = 1.0 if checked else 0.0
        self._hover = False
        self._anim = QPropertyAnimation(self, b"position", self)
        self._anim.setDuration(180)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.toggled.connect(self._start_animation)

    def _get_position(self) -> float:
        return self._position

    def _set_position(self, value: float) -> None:
        self._position = value
        self.update()

    position = Property(float, _get_position, _set_position)

    def _start_animation(self, checked: bool) -> None:
        self._anim.stop()
        target = 1.0 if checked else 0.0
        if not self.isVisible():
            self._set_position(target)
            return
        self._anim.setStartValue(self._position)
        self._anim.setEndValue(target)
        self._anim.start()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(44, 24)

    def enterEvent(self, event: QEnterEvent) -> None:  # noqa: N802
        self._hover = True
        self.update()
        super().enterEvent(event)

    def leaveEvent(self, event: object) -> None:  # noqa: N802
        self._hover = False
        self.update()
        super().leaveEvent(event)  # type: ignore[arg-type]

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        p = self._position
        rect = QRectF(1, 1, self.width() - 2, self.height() - 2)
        radius = rect.height() / 2

        off_fill = theme("surface_alt")
        on_fill = theme("accent_hover" if self._hover else "accent")
        painter.setBrush(mix(off_fill, on_fill, p))
        border = mix(theme("text_muted"), on_fill, p)
        painter.setPen(QPen(border, 1.2))
        if not self.isEnabled():
            painter.setOpacity(0.45)
        painter.drawRoundedRect(rect, radius, radius)

        knob_r = (radius - 4) + (1 if self._hover or self.isDown() else 0) + p * 0.5
        left = rect.left() + radius
        right = rect.right() - radius
        center = QPointF(left + (right - left) * p, rect.center().y())
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(mix(theme("text_muted"), theme("text"), p))
        painter.drawEllipse(center, knob_r, knob_r)
        painter.end()
