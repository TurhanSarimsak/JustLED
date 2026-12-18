"""Arayüz bileşenleri testleri."""

from __future__ import annotations

import dataclasses

import pytest
from PySide6.QtCore import QPoint, Qt

from justled.backends.mock import MockBackend
from justled.core import Battery, BatteryState, Color, Device
from justled.ui.components import (
    BatteryIndicator,
    ColorPalette,
    ColorPreview,
    ColorSwatchButton,
    DeviceCard,
    DeviceGrid,
    FlowLayout,
    HueSlider,
    LedStrip,
    ToggleSwitch,
    battery_color_key,
)


@pytest.fixture
def devices() -> list[Device]:
    backend = MockBackend()
    backend.connect()
    return backend.list_devices()


@pytest.mark.parametrize(
    ("level", "key"),
    [
        (100, "success"),
        (51, "success"),
        (50, "warning"),
        (21, "warning"),
        (20, "danger"),
        (0, "danger"),
        (None, "text_muted"),
    ],
)
def test_battery_color_thresholds(level: int | None, key: str) -> None:
    assert battery_color_key(level) == key


def test_battery_indicator(qtbot) -> None:
    widget = BatteryIndicator(Battery(76, BatteryState.DISCHARGING), "large")
    qtbot.addWidget(widget)
    assert widget.level == 76
    assert widget.color_key() == "success"
    assert widget.displayLevel == pytest.approx(76)
    widget.set_battery(Battery(10, BatteryState.CHARGING), animate=False)
    assert widget.color_key() == "danger"
    assert "şarj" in widget.toolTip()
    widget.set_battery(None)
    assert widget.level is None
    small = BatteryIndicator(size="small")
    qtbot.addWidget(small)
    assert small.width() < widget.width()
    widget.grab()
    small.grab()


def test_battery_indicator_animates(qtbot) -> None:
    widget = BatteryIndicator(Battery(10), "small")
    qtbot.addWidget(widget)
    widget.show()
    widget.set_battery(Battery(90))
    qtbot.waitUntil(lambda: widget.displayLevel == pytest.approx(90), timeout=2000)


def test_led_strip_modes(qtbot) -> None:
    strip = LedStrip([Color.WHITE] * 4)
    qtbot.addWidget(strip)
    assert strip.mode == "dots"
    strip.set_colors([Color(255, 0, 0)] * 104, off=True)
    assert strip.mode == "bar"
    strip.set_colors([])
    assert strip.mode == "empty"
    assert ColorPreview is LedStrip
    strip.grab()


def test_swatch_emits_color(qtbot) -> None:
    swatch = ColorSwatchButton(Color(1, 2, 3))
    qtbot.addWidget(swatch)
    with qtbot.waitSignal(swatch.colorChosen) as blocker:
        qtbot.mouseClick(swatch, Qt.MouseButton.LeftButton)
    assert blocker.args == [Color(1, 2, 3)]


def test_palette_emits_and_selects(qtbot) -> None:
    palette = ColorPalette()
    qtbot.addWidget(palette)
    first = palette.swatches[0]
    with qtbot.waitSignal(palette.colorChosen) as blocker:
        qtbot.mouseClick(first, Qt.MouseButton.LeftButton)
    assert blocker.args == [first.color]
    assert palette.current == first.color
    palette.select(palette.swatches[2].color)
    assert palette.swatches[2].isChecked()
    palette.select(Color(12, 34, 56))
    assert palette.custom_swatch.isChecked()


def test_hue_slider(qtbot) -> None:
    slider = HueSlider(0)
    qtbot.addWidget(slider)
    slider.resize(380, 28)
    with qtbot.waitSignal(slider.colorChanged) as blocker:
        slider.set_hue(120, emit=True)
    assert blocker.args == [Color.from_hsv(120, 1.0, 1.0)]
    with qtbot.waitSignal(slider.colorChanged):
        qtbot.mouseClick(slider, Qt.MouseButton.LeftButton, pos=QPoint(20, 14))
    assert slider.hue < 10
    slider.grab()


def test_toggle_switch(qtbot) -> None:
    toggle = ToggleSwitch()
    qtbot.addWidget(toggle)
    assert not toggle.isChecked()
    with qtbot.waitSignal(toggle.toggled) as blocker:
        qtbot.mouseClick(toggle, Qt.MouseButton.LeftButton)
    assert blocker.args == [True]
    assert toggle.isChecked()
    assert toggle.position == pytest.approx(1.0)
    toggle.setChecked(False)
    assert toggle.position == pytest.approx(0.0)
    toggle.grab()


def test_device_card(qtbot, devices: list[Device]) -> None:
    keyboard = next(d for d in devices if d.battery is not None)
    card = DeviceCard(keyboard)
    qtbot.addWidget(card)
    assert card.device_id == keyboard.id
    assert not card.battery.isHidden()
    assert card.status.text == "Bağlı"
    with qtbot.waitSignal(card.clicked) as blocker:
        qtbot.mouseClick(card, Qt.MouseButton.LeftButton)
    assert blocker.args == [keyboard.id]
    card.setSelected(True)
    assert card.isSelected()

    wired = next(d for d in devices if d.battery is None)
    card.update_device(dataclasses.replace(wired, connected=False))
    assert card.battery.isHidden()
    assert card.status.text == "Bağlantı yok"
    card.grab()


def test_device_grid_reuses_cards(qtbot, devices: list[Device]) -> None:
    grid = DeviceGrid()
    qtbot.addWidget(grid)
    grid.set_devices(devices)
    assert len(grid.cards) == len(devices)
    first_cards = grid.cards

    refreshed = [dataclasses.replace(d) for d in reversed(devices[1:])]
    grid.set_devices(refreshed)
    assert set(grid.cards) == {d.id for d in refreshed}
    for device_id, card in grid.cards.items():
        assert card is first_cards[device_id]
    assert isinstance(grid.layout(), FlowLayout)
    assert grid.layout().itemAt(0).widget() is grid.card(refreshed[0].id)


def test_device_grid_click_selects(qtbot, devices: list[Device]) -> None:
    grid = DeviceGrid()
    qtbot.addWidget(grid)
    grid.set_devices(devices)
    target = devices[2].id
    with qtbot.waitSignal(grid.deviceClicked) as blocker:
        qtbot.mouseClick(grid.card(target), Qt.MouseButton.LeftButton)
    assert blocker.args == [target]
    assert grid.selected_id == target
    assert grid.card(target).isSelected()
    assert not grid.card(devices[0].id).isSelected()


def test_flow_layout_wraps(qtbot, devices: list[Device]) -> None:
    grid = DeviceGrid()
    qtbot.addWidget(grid)
    grid.set_devices(devices)
    narrow = grid.heightForWidth(320)
    wide = grid.heightForWidth(2000)
    assert narrow > wide > 0
