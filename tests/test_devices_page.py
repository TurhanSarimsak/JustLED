from __future__ import annotations

import pytest
from PySide6.QtCore import Qt

from justled.backends import MockBackend
from justled.core import Backend, BackendError, Color, Device, DeviceManager
from justled.ui.device_service import DeviceService
from justled.ui.pages import DevicesPage


class DownOpenRGB(Backend):
    name = "openrgb"

    def connect(self) -> None:
        raise BackendError("OpenRGB'ye bağlanılamadı")

    def disconnect(self) -> None:
        pass

    @property
    def connected(self) -> bool:
        return False

    def list_devices(self) -> list[Device]:
        return []

    def set_zone_colors(self, native_id: str, zone_index: int, colors: list[Color]) -> None:
        raise BackendError("bağlı değil")


def make_page(qtbot, *backends: Backend) -> tuple[DevicesPage, DeviceService]:
    manager = DeviceManager()
    for backend in backends or (MockBackend(),):
        manager.add_backend(backend)
    service = DeviceService(manager, threaded=False)
    page = DevicesPage(service)
    qtbot.addWidget(page)
    page.resize(1100, 720)
    service.start()
    return page, service


def backend_colors(service: DeviceService, device_id: str) -> list[Color]:
    service.refresh()
    return service.device(device_id).colors


@pytest.fixture
def page_service(qtbot):
    page, service = make_page(qtbot)
    yield page, service
    service.stop()


def test_grid_populated(page_service):
    page, _service = page_service
    assert len(page.grid.cards) == 7
    assert page.content.currentIndex() == 0
    assert "7 cihaz" in page.subtitle.text()
    assert page.banner.isHidden()


def test_click_card_selects_device(page_service, qtbot):
    page, _service = page_service
    page.show()
    card = page.grid.card("mock:kb0")
    qtbot.mouseClick(card, Qt.MouseButton.LeftButton)
    assert page.selected_id == "mock:kb0"
    assert page.grid.selected_id == "mock:kb0"
    assert page.panel_title.text() == "G915 Wireless"
    assert "Logitech" in page.panel_meta.text()
    assert page.stat_leds.value.text() == "104"
    assert not page.battery.isHidden()
    assert page.zone_combo.count() == 2  # Tüm bölgeler + Keys


def test_palette_color_applies_to_selected(page_service):
    page, service = page_service
    page.select_device("mock:gpu0")
    swatch = page.palette.swatches[0]
    swatch.click()
    assert set(backend_colors(service, "mock:gpu0")) == {swatch.color}
    assert set(backend_colors(service, "mock:dram0")) != {swatch.color}


def test_zone_selection(page_service):
    page, service = page_service
    page.select_device("mock:mouse0")
    page.zone_combo.setCurrentIndex(2)  # Scroll
    assert page.selected_zone() == 1
    page.palette.swatches[0].click()
    colors = backend_colors(service, "mock:mouse0")
    assert colors[1] == page.palette.swatches[0].color
    assert colors[0] != page.palette.swatches[0].color


def test_brightness_scales_color(page_service):
    page, service = page_service
    page.select_device("mock:gpu0")
    page.palette.swatches[0].click()
    page.brightness.setValue(50)
    expected = page.palette.swatches[0].color.scaled(0.5)
    assert set(backend_colors(service, "mock:gpu0")) == {expected}


def test_sync_toggle_routes_to_set_all(page_service, monkeypatch):
    page, service = page_service
    calls: list[Color] = []
    original = service.set_all
    monkeypatch.setattr(service, "set_all", lambda c: (calls.append(c), original(c)))
    page.sync_toggle.setChecked(True)
    assert page.panel_title.text() == "Tüm cihazlar"
    page.palette.swatches[1].click()
    assert calls == [page.palette.swatches[1].color]
    for device in service.devices():
        assert set(backend_colors(service, device.id)) == {calls[0]}


def test_selection_persists_across_updates(page_service):
    page, service = page_service
    page.select_device("mock:kb0")
    service.refresh()
    assert page.selected_id == "mock:kb0"
    assert page.grid.selected_id == "mock:kb0"


def test_empty_state_and_banner(qtbot):
    page, service = make_page(qtbot, DownOpenRGB())
    try:
        assert page.content.currentIndex() == 1
        assert not page.banner.isHidden()
        with qtbot.waitSignal(service.errorsChanged, timeout=1000, raising=False):
            page.retry_button.click()
        page._dismiss_banner()
        assert page.banner.isHidden()
    finally:
        service.stop()
