"""Efektler sayfası: canlı önizlemeli efekt galerisi, ayarlar ve oynatma."""

from __future__ import annotations

import time
from typing import Any, Protocol

from PySide6.QtCore import (
    QElapsedTimer,
    QObject,
    QPointF,
    QRectF,
    QSize,
    Qt,
    QTimer,
    QVariantAnimation,
    Signal,
)
from PySide6.QtGui import (
    QEnterEvent,
    QFont,
    QFontMetrics,
    QHideEvent,
    QLinearGradient,
    QPainter,
    QPainterPath,
    QPaintEvent,
    QPen,
    QRadialGradient,
    QShowEvent,
)
from PySide6.QtWidgets import (
    QAbstractButton,
    QButtonGroup,
    QCheckBox,
    QFrame,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSlider,
    QToolButton,
    QVBoxLayout,
    QWidget,
)

from justled.core import Color, Device
from justled.core.effects import EFFECTS, Effect, EffectEngine
from justled.ui.components import (
    DEFAULT_PRESETS,
    ColorPalette,
    ColorSwatchButton,
    LedStrip,
    ToggleSwitch,
)
from justled.ui.components._util import mix, qcolor, theme, vividness
from justled.ui.theme import COLORS

FPS = 30
FRAME_MS = round(1000 / FPS)
PREVIEW_LEDS = 12
SETTINGS_WIDTH = 304

_PAGE_QSS = """
#Card QWidget {{ background: transparent; }}
#SectionTitle {{
    color: {text_muted};
    font-size: 8pt;
    font-weight: 700;
    letter-spacing: 1px;
    background: transparent;
}}
#EffectName {{ font-size: 13pt; font-weight: 700; background: transparent; }}
#ValueLabel {{ color: {text}; font-weight: 600; background: transparent; }}
#StatusPill {{
    color: {success};
    background: rgba(62, 207, 142, 28);
    border: 1px solid rgba(62, 207, 142, 90);
    border-radius: 12px;
    padding: 3px 12px;
    font-weight: 600;
}}
QPushButton#Primary {{
    min-height: 22px;
    min-width: 112px;
    padding: 10px 22px;
    border-radius: 10px;
    font-size: 10.5pt;
}}
QPushButton#Primary[running="true"] {{ background: {danger}; }}
QPushButton#Primary[running="true"]:hover {{ background: #ff6b6b; }}
QSlider::groove:horizontal {{
    height: 6px;
    border-radius: 3px;
    background: {surface_alt};
}}
QSlider::sub-page:horizontal {{ background: {accent}; border-radius: 3px; }}
QSlider::handle:horizontal {{
    background: white;
    width: 16px;
    height: 16px;
    margin: -5px 0;
    border-radius: 8px;
}}
QSlider::handle:horizontal:hover {{ background: #e9e4ff; }}
QToolButton#SlotButton {{
    background: {surface_alt};
    border: 1px solid {border};
    border-radius: 15px;
    color: {text};
    font-size: 12pt;
    font-weight: 600;
}}
QToolButton#SlotButton:hover {{ border-color: {accent}; }}
QToolButton#SlotButton:disabled {{ color: {border}; }}
QCheckBox {{ spacing: 10px; padding: 4px 0; background: transparent; }}
QCheckBox::indicator {{
    width: 18px;
    height: 18px;
    border-radius: 5px;
    border: 1px solid {border};
    background: {surface_alt};
}}
QCheckBox::indicator:checked {{ background: {accent}; border-color: {accent}; }}
QCheckBox:disabled {{ color: {text_muted}; }}
QScrollArea {{ background: transparent; border: none; }}
""".format(**COLORS)


class DeviceServiceLike(Protocol):
    """EffectsPage'in DeviceService'ten beklediği yüzey."""

    devicesChanged: Any  # noqa: N815

    def devices(self) -> list[Device]: ...

    def set_frame(self, frames: dict[tuple[str, int], list[Color]]) -> None: ...


class EffectTile(QAbstractButton):
    """Canlı mini önizlemeli, seçilebilir efekt kartı."""

    MIN_WIDTH = 140
    HEIGHT = 144

    def __init__(self, effect: Effect, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.effect = effect
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedHeight(self.HEIGHT)
        self.setMinimumWidth(self.MIN_WIDTH)
        self.setToolTip(effect.description)
        self.setAccessibleName(effect.name)
        self._colors: list[Color] = effect.render(0.0, PREVIEW_LEDS)
        self._hover = 0.0
        self._anim = QVariantAnimation(self, duration=160)
        self._anim.valueChanged.connect(self._set_hover)

    @property
    def preview_colors(self) -> list[Color]:
        return list(self._colors)

    def set_time(self, t: float) -> None:
        """Önizlemeyi t anına göre yeniden çizer."""
        colors = self.effect.render(t, PREVIEW_LEDS)
        if colors != self._colors:
            self._colors = colors
            self.update()

    def _set_hover(self, value: object) -> None:
        self._hover = float(value)  # type: ignore[arg-type]
        self.update()

    def _animate(self, target: float) -> None:
        self._anim.stop()
        self._anim.setStartValue(self._hover)
        self._anim.setEndValue(target)
        self._anim.start()

    def enterEvent(self, event: QEnterEvent) -> None:  # noqa: N802
        self._animate(1.0)
        super().enterEvent(event)

    def leaveEvent(self, event: Any) -> None:  # noqa: N802
        self._animate(0.0)
        super().leaveEvent(event)

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(self.MIN_WIDTH + 20, self.HEIGHT)

    def paintEvent(self, event: QPaintEvent) -> None:  # noqa: N802
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        checked = self.isChecked()
        rect = QRectF(self.rect()).adjusted(1, 1, -1, -1)

        # Kart zemini ve kenarlık
        bg = mix(theme("surface"), theme("surface_alt"), self._hover * 0.7)
        if checked:
            bg = mix(bg, theme("accent"), 0.08)
            border = QPen(theme("accent"), 2)
        else:
            border = QPen(mix(theme("border"), theme("text_muted", 160), self._hover * 0.6), 1)
        p.setPen(border)
        p.setBrush(bg)
        p.drawRoundedRect(rect, 14, 14)

        self._paint_preview(p, QRectF(12, 12, rect.width() - 22, 68))

        # Metinler
        font = QFont(self.font())
        font.setPointSizeF(10.5)
        font.setWeight(QFont.Weight.DemiBold)
        p.setFont(font)
        p.setPen(theme("text"))
        text_w = rect.width() - 30
        metrics = QFontMetrics(font)
        name = metrics.elidedText(self.effect.name, Qt.TextElideMode.ElideRight, round(text_w))
        p.drawText(QRectF(16, 88, text_w, 22), Qt.AlignmentFlag.AlignVCenter, name)
        font.setPointSizeF(8.5)
        font.setWeight(QFont.Weight.Normal)
        p.setFont(font)
        p.setPen(theme("text_muted"))
        desc = QFontMetrics(font).elidedText(
            self.effect.description, Qt.TextElideMode.ElideRight, round(text_w)
        )
        p.drawText(QRectF(16, 110, text_w, 20), Qt.AlignmentFlag.AlignVCenter, desc)

        if checked:  # Sağ üstte seçim rozeti
            center = QPointF(rect.right() - 20, 24)
            p.setPen(QPen(theme("surface"), 2))
            p.setBrush(theme("accent"))
            p.drawEllipse(center, 9, 9)
            pen = QPen(qcolor(Color.WHITE), 1.8)
            pen.setCapStyle(Qt.PenCapStyle.RoundCap)
            p.setPen(pen)
            p.drawPolyline(
                [center + QPointF(-4, 0), center + QPointF(-1, 3), center + QPointF(4, -3)]
            )
        p.end()

    def _paint_preview(self, p: QPainter, area: QRectF) -> None:
        path = QPainterPath()
        path.addRoundedRect(area, 10, 10)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(theme("bg"))
        p.drawPath(path)

        colors = self._colors
        count = len(colors)
        p.save()
        p.setClipPath(path)
        # Ortam ışığı: LED renklerinin yumuşak yansıması
        wash = QLinearGradient(area.topLeft(), area.topRight())
        for i, color in enumerate(colors):
            wash.setColorAt((i + 0.5) / count, qcolor(color, round(70 * vividness(color))))
        p.setBrush(wash)
        p.drawRect(area)
        fade = QLinearGradient(area.topLeft(), area.bottomLeft())
        fade.setColorAt(0.0, theme("bg", 190))
        fade.setColorAt(0.5, theme("bg", 40))
        fade.setColorAt(1.0, theme("bg", 190))
        p.setBrush(fade)
        p.drawRect(area)

        step = area.width() / count
        dot = min(step * 0.55, 9.0)
        cy = area.center().y()
        for i, color in enumerate(colors):
            center = QPointF(area.left() + step * (i + 0.5), cy)
            strength = vividness(color)
            if strength > 0.05:
                glow = QRadialGradient(center, dot * 2.0)
                glow.setColorAt(0.0, qcolor(color, round(170 * strength)))
                glow.setColorAt(0.5, qcolor(color, round(50 * strength)))
                glow.setColorAt(1.0, qcolor(color, 0))
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(glow)
                p.drawEllipse(center, dot * 2.0, dot * 2.0)
            if strength < 0.04:
                p.setPen(QPen(theme("border"), 1))
                p.setBrush(theme("surface_alt"))
            else:
                p.setPen(QPen(qcolor(Color.WHITE, 50), 1))
                p.setBrush(qcolor(color))
            p.drawEllipse(center, dot / 2, dot / 2)
        p.restore()
        p.setPen(QPen(theme("border", 160), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRoundedRect(area, 10, 10)


class _TileGrid(QWidget):
    """Kartları genişliğe göre eşit sütunlara yayan duyarlı ızgara."""

    SPACING = 16

    def __init__(self) -> None:
        super().__init__()
        self.tiles: list[EffectTile] = []

    def add_tile(self, tile: EffectTile) -> None:
        tile.setParent(self)
        self.tiles.append(tile)
        self._relayout()

    def _columns(self, width: int) -> int:
        return max(1, (width + self.SPACING) // (EffectTile.MIN_WIDTH + self.SPACING))

    def _relayout(self) -> None:
        width = max(self.width(), EffectTile.MIN_WIDTH)
        cols = min(self._columns(width), max(len(self.tiles), 1))
        tile_w = (width - self.SPACING * (cols - 1)) / cols
        for i, tile in enumerate(self.tiles):
            row, col = divmod(i, cols)
            x = round(col * (tile_w + self.SPACING))
            y = row * (EffectTile.HEIGHT + self.SPACING)
            tile.setGeometry(x, y, round(tile_w), EffectTile.HEIGHT)
        rows = -(-len(self.tiles) // cols)
        self.setMinimumHeight(rows * EffectTile.HEIGHT + (rows - 1) * self.SPACING)

    def resizeEvent(self, event: Any) -> None:  # noqa: N802
        super().resizeEvent(event)
        self._relayout()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(3 * EffectTile.MIN_WIDTH + 2 * self.SPACING, self.minimumHeight())


def _section(text: str) -> QLabel:
    label = QLabel(text.upper())
    label.setObjectName("SectionTitle")
    return label


class _ValueRow(QWidget):
    """Başlık + sağda değer etiketi + kaydırıcı."""

    def __init__(self, title: str, minimum: int, maximum: int, value: int) -> None:
        super().__init__()
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(8)
        head = QHBoxLayout()
        head.addWidget(QLabel(title))
        head.addStretch(1)
        self.value_label = QLabel()
        self.value_label.setObjectName("ValueLabel")
        head.addWidget(self.value_label)
        layout.addLayout(head)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(minimum, maximum)
        self.slider.setValue(value)
        self.slider.setCursor(Qt.CursorShape.PointingHandCursor)
        self.slider.setFixedHeight(22)
        layout.addWidget(self.slider)


class EffectsPage(QWidget):
    """Efekt galerisi, efekt ayarları ve Başlat/Durdur denetimi."""

    runningChanged = Signal(bool)  # noqa: N815

    def __init__(self, service: QObject, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.service: DeviceServiceLike = service  # type: ignore[assignment]
        self.setStyleSheet(_PAGE_QSS)
        self.effects: dict[str, Effect] = {key: cls() for key, cls in EFFECTS.items()}
        self.engine = EffectEngine()
        self.tiles: dict[str, EffectTile] = {}
        self._current_key = ""
        self._slot_index = 0
        self._device_checks: dict[str, QCheckBox] = {}
        self._unchecked: set[str] = set()
        self._epoch = time.monotonic()

        self._clock = QElapsedTimer()
        self._run_timer = QTimer(self)
        self._run_timer.setTimerType(Qt.TimerType.PreciseTimer)
        self._run_timer.setInterval(FRAME_MS)
        self._run_timer.timeout.connect(self._tick)
        self._preview_timer = QTimer(self)
        self._preview_timer.setInterval(FRAME_MS)
        self._preview_timer.timeout.connect(self._animate_previews)

        root = QVBoxLayout(self)
        root.setContentsMargins(32, 32, 32, 24)
        root.setSpacing(24)
        root.addLayout(self._build_header())
        body = QHBoxLayout()
        body.setSpacing(24)
        body.addWidget(self._build_gallery(), 1)
        body.addWidget(self._build_settings())
        root.addLayout(body, 1)

        self.select_effect("rainbow_wave")
        devices_changed = getattr(service, "devicesChanged", None)
        if devices_changed is not None:
            devices_changed.connect(self._on_devices_changed)
        self._on_devices_changed(self.service.devices())

    # --- Kurulum --------------------------------------------------------
    def _build_header(self) -> QHBoxLayout:
        header = QHBoxLayout()
        header.setSpacing(16)
        titles = QVBoxLayout()
        titles.setSpacing(4)
        title = QLabel("Efektler")
        title.setObjectName("PageTitle")
        subtitle = QLabel("Bir efekt seç, ayarla ve tüm cihazlarında aynı anda oynat.")
        subtitle.setObjectName("PageSubtitle")
        titles.addWidget(title)
        titles.addWidget(subtitle)
        header.addLayout(titles, 1)

        self.status_label = QLabel("●  Oynatılıyor")
        self.status_label.setObjectName("StatusPill")
        self.status_label.setVisible(False)
        header.addWidget(self.status_label, 0, Qt.AlignmentFlag.AlignVCenter)

        self.start_button = QPushButton()
        self.start_button.setObjectName("Primary")
        self.start_button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.start_button.clicked.connect(self.toggle)
        header.addWidget(self.start_button, 0, Qt.AlignmentFlag.AlignVCenter)
        self._update_run_ui()
        return header

    def _build_gallery(self) -> QScrollArea:
        container = _TileGrid()
        group = QButtonGroup(self)
        group.setExclusive(True)
        for key, effect in self.effects.items():
            tile = EffectTile(effect)
            tile.clicked.connect(lambda _=False, k=key: self.select_effect(k))
            group.addButton(tile)
            container.add_tile(tile)
            self.tiles[key] = tile
        scroll = QScrollArea()
        scroll.setWidget(container)
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        return scroll

    def _build_settings(self) -> QFrame:
        card = QFrame()
        card.setObjectName("Card")
        card.setFixedWidth(SETTINGS_WIDTH)
        outer = QVBoxLayout(card)
        outer.setContentsMargins(0, 0, 0, 0)
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        outer.addWidget(scroll)

        inner = QWidget()
        layout = QVBoxLayout(inner)
        layout.setContentsMargins(24, 24, 24, 24)
        layout.setSpacing(16)
        scroll.setWidget(inner)

        layout.addWidget(_section("Seçili efekt"))
        self.effect_name = QLabel()
        self.effect_name.setObjectName("EffectName")
        self.effect_desc = QLabel()
        self.effect_desc.setObjectName("Muted")
        name_box = QVBoxLayout()
        name_box.setSpacing(2)
        name_box.addWidget(self.effect_name)
        name_box.addWidget(self.effect_desc)
        layout.addLayout(name_box)
        self.preview = LedStrip(height=28)
        layout.addWidget(self.preview)

        layout.addWidget(self._divider())
        self.speed_row = _ValueRow("Hız", 1, 50, 10)
        self.speed_row.slider.valueChanged.connect(self._on_speed)
        self.speed_slider = self.speed_row.slider
        layout.addWidget(self.speed_row)
        self.brightness_row = _ValueRow("Parlaklık", 0, 100, 100)
        self.brightness_row.slider.valueChanged.connect(self._on_brightness)
        self.brightness_slider = self.brightness_row.slider
        layout.addWidget(self.brightness_row)

        self.colors_box = QWidget()
        colors_layout = QVBoxLayout(self.colors_box)
        colors_layout.setContentsMargins(0, 0, 0, 0)
        colors_layout.setSpacing(12)
        colors_layout.addWidget(self._divider())
        colors_layout.addWidget(_section("Renkler"))
        slots_row = QHBoxLayout()
        slots_row.setSpacing(4)
        self._slots_layout = QHBoxLayout()
        self._slots_layout.setSpacing(4)
        slots_row.addLayout(self._slots_layout)
        slots_row.addStretch(1)
        self.remove_slot_button = self._slot_tool("−", "Rengi kaldır", self._remove_slot)
        self.add_slot_button = self._slot_tool("+", "Renk ekle", self._add_slot)
        slots_row.addWidget(self.remove_slot_button)
        slots_row.addWidget(self.add_slot_button)
        colors_layout.addLayout(slots_row)
        self._slot_group = QButtonGroup(self)
        self._slot_group.setExclusive(True)
        self.slots: list[ColorSwatchButton] = []
        presets = [Color.from_hex(h) for h in DEFAULT_PRESETS[:7]]
        self.palette = ColorPalette(presets, diameter=20)
        self.palette.colorChosen.connect(self._on_palette_color)
        colors_layout.addWidget(self.palette)
        layout.addWidget(self.colors_box)

        layout.addWidget(self._divider())
        layout.addWidget(_section("Hedef cihazlar"))
        all_row = QHBoxLayout()
        all_row.addWidget(QLabel("Tüm cihazlar"))
        all_row.addStretch(1)
        self.all_toggle = ToggleSwitch(checked=True)
        self.all_toggle.toggled.connect(self._on_all_toggled)
        all_row.addWidget(self.all_toggle)
        layout.addLayout(all_row)
        self.device_list = QWidget()
        self._device_layout = QVBoxLayout(self.device_list)
        self._device_layout.setContentsMargins(0, 0, 0, 0)
        self._device_layout.setSpacing(0)
        self.device_list.setVisible(False)
        layout.addWidget(self.device_list)
        self.no_devices = QLabel("LED'li cihaz bulunamadı.")
        self.no_devices.setObjectName("Muted")
        layout.addWidget(self.no_devices)
        layout.addStretch(1)
        return card

    def _divider(self) -> QFrame:
        line = QFrame()
        line.setFixedHeight(1)
        line.setStyleSheet(f"background: {COLORS['border']};")
        return line

    def _slot_tool(self, text: str, tip: str, slot: Any) -> QToolButton:
        button = QToolButton()
        button.setObjectName("SlotButton")
        button.setText(text)
        button.setToolTip(tip)
        button.setFixedSize(30, 30)
        button.setCursor(Qt.CursorShape.PointingHandCursor)
        button.clicked.connect(slot)
        return button

    # --- Efekt seçimi ve ayarlar ----------------------------------------
    @property
    def current_effect(self) -> Effect:
        return self.effects[self._current_key]

    @property
    def current_key(self) -> str:
        return self._current_key

    def select_effect(self, key: str) -> None:
        """Efekti seçer; çalışıyorsa motor hemen yeni efekte geçer."""
        if key not in self.effects:
            raise KeyError(key)
        self._current_key = key
        effect = self.effects[key]
        self.tiles[key].setChecked(True)
        self.engine.effect = effect
        self.effect_name.setText(effect.name)
        self.effect_desc.setText(effect.description)
        for row, value in (
            (self.speed_row, round(effect.speed * 10)),
            (self.brightness_row, round(effect.brightness * 100)),
        ):
            row.slider.blockSignals(True)
            row.slider.setValue(value)
            row.slider.blockSignals(False)
        self._refresh_value_labels()
        self.speed_row.setVisible(effect.period() is not None)
        self._slot_index = 0
        self._rebuild_slots()
        self.colors_box.setVisible(effect.uses_colors)
        self._update_preview()

    def _refresh_value_labels(self) -> None:
        effect = self.current_effect
        self.speed_row.value_label.setText(f"{effect.speed:.1f}×")
        self.brightness_row.value_label.setText(f"%{round(effect.brightness * 100)}")

    def _on_speed(self, value: int) -> None:
        self.current_effect.speed = value / 10
        self._refresh_value_labels()

    def _on_brightness(self, value: int) -> None:
        self.current_effect.brightness = value / 100
        self._refresh_value_labels()
        self._update_preview()

    def _rebuild_slots(self) -> None:
        for slot in self.slots:
            self._slot_group.removeButton(slot)
            slot.deleteLater()
        self.slots = []
        effect = self.current_effect
        for i, color in enumerate(effect.colors):
            slot = ColorSwatchButton(color, diameter=26)
            slot.clicked.connect(lambda _=False, idx=i: self._select_slot(idx))
            self._slot_group.addButton(slot)
            self._slots_layout.addWidget(slot)
            self.slots.append(slot)
        variable = effect.max_colors > effect.min_colors
        self.add_slot_button.setVisible(variable)
        self.remove_slot_button.setVisible(variable)
        self.add_slot_button.setEnabled(len(effect.colors) < effect.max_colors)
        self.remove_slot_button.setEnabled(len(effect.colors) > effect.min_colors)
        if self.slots:
            self._select_slot(min(self._slot_index, len(self.slots) - 1))

    def _select_slot(self, index: int) -> None:
        self._slot_index = index
        self.slots[index].setChecked(True)
        self.palette.select(self.current_effect.colors[index])

    def _on_palette_color(self, color: Color) -> None:
        effect = self.current_effect
        if not effect.colors:
            return
        effect.colors[self._slot_index] = color
        self.slots[self._slot_index].set_color(color)
        self._update_preview()

    def _add_slot(self) -> None:
        effect = self.current_effect
        if len(effect.colors) >= effect.max_colors:
            return
        effect.colors.append(effect.colors[self._slot_index])
        self._slot_index = len(effect.colors) - 1
        self._rebuild_slots()

    def _remove_slot(self) -> None:
        effect = self.current_effect
        if len(effect.colors) <= effect.min_colors:
            return
        del effect.colors[self._slot_index]
        self._slot_index = max(0, self._slot_index - 1)
        self._rebuild_slots()
        self._update_preview()

    # --- Hedef cihazlar --------------------------------------------------
    def _on_devices_changed(self, devices: list[Device]) -> None:
        for check in self._device_checks.values():
            check.deleteLater()
        self._device_checks = {}
        for device in devices:
            if device.led_count <= 0:
                continue
            check = QCheckBox(f"{device.name}  ·  {device.led_count} LED")
            check.setCursor(Qt.CursorShape.PointingHandCursor)
            check.setChecked(device.id not in self._unchecked)
            check.toggled.connect(lambda on, did=device.id: self._on_device_checked(did, on))
            self._device_layout.addWidget(check)
            self._device_checks[device.id] = check
        self.no_devices.setVisible(not self._device_checks)
        self._apply_targets()

    def _on_device_checked(self, device_id: str, checked: bool) -> None:
        if checked:
            self._unchecked.discard(device_id)
        else:
            self._unchecked.add(device_id)
        self._apply_targets()

    def _on_all_toggled(self, checked: bool) -> None:
        self.device_list.setVisible(not checked)
        self._apply_targets()

    def _apply_targets(self) -> None:
        if self.all_toggle.isChecked():
            self.engine.set_targets(None)
        else:
            self.engine.set_targets(
                did for did, check in self._device_checks.items() if check.isChecked()
            )

    def set_device_checked(self, device_id: str, checked: bool) -> None:
        """Tek bir hedef cihazı seçer veya bırakır."""
        if device_id in self._device_checks:
            self._device_checks[device_id].setChecked(checked)

    # --- Oynatma ---------------------------------------------------------
    @property
    def is_running(self) -> bool:
        return self._run_timer.isActive()

    def start(self) -> None:
        """Efekti ~30 fps ile cihazlara göndermeye başlar."""
        if self.is_running:
            return
        self._clock.start()
        self._run_timer.start()
        self._tick()
        self._update_run_ui()
        self.runningChanged.emit(True)

    def stop(self) -> None:
        """Oynatmayı durdurur; cihazlarda son kare kalır."""
        if not self.is_running:
            return
        self._run_timer.stop()
        self._update_run_ui()
        self.runningChanged.emit(False)

    def toggle(self) -> None:
        if self.is_running:
            self.stop()
        else:
            self.start()

    def _tick(self) -> None:
        t = self._clock.elapsed() / 1000
        frames = self.engine.frame(self.service.devices(), t)
        if frames:
            self.service.set_frame(frames)

    def _update_run_ui(self) -> None:
        running = self.is_running
        self.start_button.setText("■   Durdur" if running else "▶   Başlat")
        self.start_button.setProperty("running", running)
        self.start_button.style().unpolish(self.start_button)
        self.start_button.style().polish(self.start_button)
        self.status_label.setVisible(running)

    # --- Önizleme animasyonu ----------------------------------------------
    def _animate_previews(self) -> None:
        t = time.monotonic() - self._epoch
        for tile in self.tiles.values():
            tile.set_time(t)
        self._update_preview(t)

    def _update_preview(self, t: float | None = None) -> None:
        if t is None:
            t = time.monotonic() - self._epoch
        self.preview.set_colors(self.current_effect.render(t, 32))

    def showEvent(self, event: QShowEvent) -> None:  # noqa: N802
        super().showEvent(event)
        self._preview_timer.start()

    def hideEvent(self, event: QHideEvent) -> None:  # noqa: N802
        super().hideEvent(event)
        self._preview_timer.stop()

    def sizeHint(self) -> QSize:  # noqa: N802
        return QSize(900, 640)


__all__ = ["EffectTile", "EffectsPage"]
