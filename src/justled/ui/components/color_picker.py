"""Renk seçim bileşenleri: yuvarlak renk düğmesi, hazır palet ve ton kaydırıcısı."""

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
    QConicalGradient,
    QEnterEvent,
    QKeyEvent,
    QLinearGradient,
    QMouseEvent,
    QPainter,
    QPaintEvent,
    QPen,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QColorDialog,
    QHBoxLayout,
    QSizePolicy,
    QWidget,
)

from justled.core import Color
from justled.ui.components._util import qcolor, theme

DEFAULT_PRESETS: tuple[str, ...] = (
    "#ff1744",
    "#ff8c00",
    "#ffd600",
    "#00e676",
    "#00e5ff",
    "#2979ff",
    "#7c5cff",
    "#ff4fd8",
    "#ffffff",
)


class ColorSwatchButton(QAbstractButton):
    """Yuvarlak renk örneği; tıklanınca colorChosen(Color) yayar."""

    colorChosen = Signal(object)  # noqa: N815

    def __init__(
        self,
        color: Color = Color.WHITE,
        diameter: int = 30,
        custom: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._color = color
        self._custom = custom
        self._hover = 0.0
        self._diameter = diameter
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(diameter + 8, diameter + 8)
        self.setToolTip("Özel renk" if custom else color.to_hex().upper())
        self._anim = QPropertyAnimation(self, b"hoverProgress", self)
        self._anim.setDuration(160)
        self._anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.clicked.connect(self._on_clicked)

    def _get_hover(self) -> float:
        return self._hover

    def _set_hover(self, value: float) -> None:
        self._hover = value
        self.update()

    hoverProgress = Property(float, _get_hover, _set_hover)  # noqa: N815

    @property
    def color(self) -> Color:
        return self._color

    @property
    def is_custom(self) -> bool:
        return self._custom

    def set_color(self, color: Color) -> None:
        self._color = color
        if not self._custom:
            self.setToolTip(color.to_hex().upper())
        self.update()

    def _on_clicked(self) -> None:
        if not self._custom:
            self.colorChosen.emit(self._color)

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

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self._diameter + 8, self._diameter + 8)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        center = QPointF(self.width() / 2, self.height() / 2)
        r = self._diameter / 2 - 2 + self._hover * 1.5

        if self.isChecked():
            painter.setPen(QPen(theme("text"), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(center, r + 3, r + 3)

        painter.setPen(QPen(qcolor(Color.WHITE, 30 + round(40 * self._hover)), 1))
        if self._custom:
            grad = QConicalGradient(center, 90)
            for i in range(7):
                grad.setColorAt(i / 6, qcolor(Color.from_hsv(i * 60, 0.85, 1.0)))
            painter.setBrush(grad)
            painter.drawEllipse(center, r, r)
            painter.setBrush(theme("surface"))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.drawEllipse(center, r * 0.55, r * 0.55)
            pen = QPen(theme("text"), 1.8, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap)
            painter.setPen(pen)
            s = r * 0.28
            painter.drawLine(
                QPointF(center.x() - s, center.y()), QPointF(center.x() + s, center.y())
            )
            painter.drawLine(
                QPointF(center.x(), center.y() - s), QPointF(center.x(), center.y() + s)
            )
        else:
            painter.setBrush(qcolor(self._color))
            painter.drawEllipse(center, r, r)
            # Hafif üst parlaklık
            shine = QLinearGradient(center.x(), center.y() - r, center.x(), center.y() + r)
            shine.setColorAt(0.0, qcolor(Color.WHITE, 70))
            shine.setColorAt(0.55, qcolor(Color.WHITE, 0))
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(shine)
            painter.drawEllipse(center, r, r)
        painter.end()


class ColorPalette(QWidget):
    """Hazır renk örnekleri ve QColorDialog açan özel renk düğmesi."""

    colorChosen = Signal(object)  # noqa: N815

    def __init__(
        self,
        presets: Sequence[Color] | None = None,
        diameter: int = 28,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        colors = (
            list(presets) if presets is not None else [Color.from_hex(h) for h in DEFAULT_PRESETS]
        )
        layout = QHBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(4)
        self._group = QButtonGroup(self)
        self._group.setExclusive(True)
        self.swatches: list[ColorSwatchButton] = []
        for color in colors:
            swatch = ColorSwatchButton(color, diameter, parent=self)
            swatch.colorChosen.connect(self._emit)
            self._group.addButton(swatch)
            layout.addWidget(swatch)
            self.swatches.append(swatch)
        self.custom_swatch = ColorSwatchButton(Color.WHITE, diameter, custom=True, parent=self)
        self.custom_swatch.clicked.connect(self._pick_custom)
        self._group.addButton(self.custom_swatch)
        layout.addWidget(self.custom_swatch)
        layout.addStretch(1)
        self._current: Color | None = None

    @property
    def current(self) -> Color | None:
        return self._current

    def select(self, color: Color) -> None:
        """Eşleşen hazır rengi seçili gösterir (sinyal yaymaz)."""
        self._current = color
        for swatch in self.swatches:
            if swatch.color == color:
                swatch.setChecked(True)
                return
        self.custom_swatch.set_color(color)
        self.custom_swatch.setChecked(True)

    def _emit(self, color: Color) -> None:
        self._current = color
        self.colorChosen.emit(color)

    def _pick_custom(self) -> None:
        start = self._current or Color.WHITE
        chosen = QColorDialog.getColor(qcolor(start), self, "Özel renk seç")
        if chosen.isValid():
            color = Color(chosen.red(), chosen.green(), chosen.blue())
            self.custom_swatch.set_color(color)
            self._emit(color)


class HueSlider(QWidget):
    """Gökkuşağı degradeli ton kaydırıcısı; colorChanged(Color) yayar."""

    colorChanged = Signal(object)  # noqa: N815
    hueChanged = Signal(float)  # noqa: N815

    def __init__(self, hue: float = 0.0, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._hue = hue % 360
        self.setFixedHeight(28)
        self.setMinimumWidth(120)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)

    @property
    def hue(self) -> float:
        return self._hue

    @property
    def color(self) -> Color:
        return Color.from_hsv(self._hue, 1.0, 1.0)

    def set_hue(self, hue: float, emit: bool = False) -> None:
        """Tonu ayarlar (0-360); emit True ise sinyalleri yayar."""
        hue = max(0.0, min(360.0, hue))
        if hue == self._hue:
            return
        self._hue = hue
        self.update()
        if emit:
            self.hueChanged.emit(hue)
            self.colorChanged.emit(self.color)

    def _track(self) -> QRectF:
        h = 10.0
        pad = self.height() / 2
        return QRectF(pad, (self.height() - h) / 2, self.width() - 2 * pad, h)

    def _hue_at(self, x: float) -> float:
        track = self._track()
        return (x - track.left()) / max(track.width(), 1) * 360

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.button() == Qt.MouseButton.LeftButton:
            self.set_hue(self._hue_at(event.position().x()), emit=True)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802
        if event.buttons() & Qt.MouseButton.LeftButton:
            self.set_hue(self._hue_at(event.position().x()), emit=True)

    def keyPressEvent(self, event: QKeyEvent) -> None:  # noqa: N802
        step = 10.0 if event.modifiers() & Qt.KeyboardModifier.ShiftModifier else 2.0
        if event.key() in (Qt.Key.Key_Left, Qt.Key.Key_Down):
            self.set_hue(self._hue - step, emit=True)
        elif event.key() in (Qt.Key.Key_Right, Qt.Key.Key_Up):
            self.set_hue(self._hue + step, emit=True)
        else:
            super().keyPressEvent(event)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        track = self._track()
        grad = QLinearGradient(track.topLeft(), track.topRight())
        for i in range(13):
            grad.setColorAt(i / 12, qcolor(Color.from_hsv(i * 30, 1.0, 1.0)))
        painter.setPen(Qt.PenStyle.NoPen)
        painter.setBrush(grad)
        painter.drawRoundedRect(track, track.height() / 2, track.height() / 2)

        x = track.left() + self._hue / 360 * track.width()
        center = QPointF(x, self.height() / 2)
        r = self.height() / 2 - 3
        painter.setBrush(qcolor(Color.BLACK, 90))
        painter.drawEllipse(center + QPointF(0, 1.2), r + 0.5, r + 0.5)
        painter.setBrush(qcolor(Color.WHITE))
        painter.drawEllipse(center, r, r)
        painter.setBrush(qcolor(self.color))
        painter.drawEllipse(center, r - 3.5, r - 3.5)
        if self.hasFocus():
            painter.setPen(QPen(theme("accent"), 2))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawEllipse(center, r + 2.5, r + 2.5)
        painter.end()
