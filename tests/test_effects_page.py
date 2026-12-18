"""EffectsPage arayüz testleri (sahte DeviceService ile)."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QObject, Qt, Signal

from justled.core import Color, Device, DeviceType, Zone
from justled.core.effects import EFFECTS
from justled.ui.pages.effects_page import EffectsPage


def _device(native_id: str, *zones: int) -> Device:
    return Device(
        "mock",
        native_id,
        native_id.title(),
        DeviceType.KEYBOARD,
        zones=[Zone(f"Z{i}", [Color.BLACK] * n) for i, n in enumerate(zones)],
    )


class FakeService(QObject):
    devicesChanged = Signal(list)  # noqa: N815
    errorsChanged = Signal(dict)  # noqa: N815
    busyChanged = Signal(bool)  # noqa: N815

    def __init__(self, devices: list[Device]) -> None:
        super().__init__()
        self._devices = devices
        self.frames: list[dict[tuple[str, int], list[Color]]] = []

    def devices(self) -> list[Device]:
        return self._devices

    def set_frame(self, frames: dict[tuple[str, int], list[Color]]) -> None:
        self.frames.append(frames)


@pytest.fixture
def service() -> FakeService:
    return FakeService([_device("kb", 6, 3), _device("mouse", 2), _device("dongle")])


@pytest.fixture
def page(qtbot, service: FakeService) -> EffectsPage:
    widget = EffectsPage(service)
    qtbot.addWidget(widget)
    widget.resize(900, 640)
    widget.show()
    yield widget
    widget.stop()


def test_gallery_has_tile_per_effect(page: EffectsPage) -> None:
    assert set(page.tiles) == set(EFFECTS)
    assert sum(tile.isChecked() for tile in page.tiles.values()) == 1
    assert page.start_button.text().endswith("Başlat")


def test_clicking_tile_selects_effect(qtbot, page: EffectsPage) -> None:
    qtbot.mouseClick(page.tiles["breathing"], Qt.MouseButton.LeftButton)
    assert page.current_key == "breathing"
    assert page.tiles["breathing"].isChecked()
    assert page.engine.effect is page.effects["breathing"]
    assert page.effect_name.text() == "Nefes"
    assert page.colors_box.isVisibleTo(page)
    page.select_effect("rainbow")
    assert not page.colors_box.isVisibleTo(page)


def test_tile_previews_animate(qtbot, page: EffectsPage) -> None:
    tile = page.tiles["rainbow"]
    first = tile.preview_colors
    qtbot.waitUntil(lambda: tile.preview_colors != first, timeout=2000)


def test_sliders_update_effect(page: EffectsPage) -> None:
    page.select_effect("wave")
    page.speed_slider.setValue(25)
    page.brightness_slider.setValue(40)
    effect = page.effects["wave"]
    assert effect.speed == pytest.approx(2.5)
    assert effect.brightness == pytest.approx(0.4)
    assert page.brightness_row.value_label.text() == "%40"


def test_palette_sets_slot_color(page: EffectsPage) -> None:
    page.select_effect("color_cycle")
    count = len(page.effects["color_cycle"].colors)
    page.add_slot_button.click()
    assert len(page.slots) == count + 1
    red = Color(255, 0, 0)
    page.palette.colorChosen.emit(red)
    assert page.effects["color_cycle"].colors[-1] == red
    page.remove_slot_button.click()
    assert len(page.effects["color_cycle"].colors) == count


def test_start_sends_frames_and_stop_halts(qtbot, page: EffectsPage, service: FakeService) -> None:
    page.select_effect("rainbow_wave")
    qtbot.mouseClick(page.start_button, Qt.MouseButton.LeftButton)
    assert page.is_running
    assert page.start_button.text().endswith("Durdur")
    qtbot.waitUntil(lambda: len(service.frames) >= 3, timeout=2000)
    frame = service.frames[-1]
    assert set(frame) == {("mock:kb", 0), ("mock:kb", 1), ("mock:mouse", 0)}
    assert len(frame[("mock:kb", 0)]) == 6

    page.stop()
    assert not page.is_running
    sent = len(service.frames)
    qtbot.wait(150)
    assert len(service.frames) == sent


def test_target_selection_limits_frames(qtbot, page: EffectsPage, service: FakeService) -> None:
    page.all_toggle.setChecked(False)
    assert page.device_list.isVisibleTo(page)
    page.set_device_checked("mock:kb", False)
    page.start()
    qtbot.waitUntil(lambda: bool(service.frames), timeout=2000)
    assert set(service.frames[-1]) == {("mock:mouse", 0)}


def test_devices_changed_rebuilds_targets(page: EffectsPage, service: FakeService) -> None:
    service.devicesChanged.emit([_device("strip", 10)])
    assert list(page._device_checks) == ["mock:strip"]
    service.devicesChanged.emit([])
    assert page.no_devices.isVisibleTo(page)


def test_keeps_running_when_hidden(qtbot, page: EffectsPage, service: FakeService) -> None:
    page.start()
    page.hide()
    count = len(service.frames)
    qtbot.waitUntil(lambda: len(service.frames) > count + 1, timeout=2000)
    assert page.is_running
