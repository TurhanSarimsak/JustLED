"""Masaüstü widget'ı testleri."""

from __future__ import annotations

import dataclasses

import pytest
from PySide6.QtCore import QObject, QPoint, QRect, QSettings, Qt, Signal

from justled.backends.mock import default_devices
from justled.core import Battery, BatteryState, Color, Device
from justled.widget import DesktopWidget, WidgetSettings, snap_to_edges
from justled.widget.panel import battery_status_text, preview_colors, turkish_upper


class FakeService(QObject):
    """DeviceService ile aynı yüzeye sahip küçük sahte servis."""

    devicesChanged = Signal(list)  # noqa: N815
    errorsChanged = Signal(dict)  # noqa: N815
    busyChanged = Signal(bool)  # noqa: N815

    def __init__(self, devices: list[Device] | None = None) -> None:
        super().__init__()
        self._devices = default_devices() if devices is None else devices
        self.set_all_calls: list[Color] = []

    def devices(self) -> list[Device]:
        return list(self._devices)

    def set_all(self, color: Color) -> None:
        self.set_all_calls.append(color)

    def publish(self, devices: list[Device]) -> None:
        self._devices = devices
        self.devicesChanged.emit(list(devices))


@pytest.fixture
def settings(tmp_path) -> QSettings:
    return QSettings(str(tmp_path / "widget.ini"), QSettings.Format.IniFormat)


@pytest.fixture
def service() -> FakeService:
    return FakeService()


@pytest.fixture
def widget(qtbot, service, settings) -> DesktopWidget:
    w = DesktopWidget(service, settings)
    qtbot.addWidget(w)
    return w


def _ids(devices: list[Device], pred) -> list[str]:
    return [d.id for d in devices if pred(d)]


def test_builds_rows_from_devices(widget, service):
    devices = service.devices()
    panel = widget.panel
    assert list(panel.battery_rows) == _ids(devices, lambda d: d.battery is not None)
    assert list(panel.light_rows) == _ids(devices, lambda d: d.led_count > 0)
    assert len(panel.battery_chips) == len(panel.battery_rows)
    assert len(panel.led_chips) == len(panel.light_rows)
    assert not panel.battery_empty.isVisibleTo(panel)


def test_low_battery_and_charging_flags(widget):
    rows = widget.panel.battery_rows
    assert rows["mock:mouse0"].is_low
    assert not rows["mock:kb0"].is_low
    assert not rows["mock:kb0"].is_charging


def test_charging_status():
    device = default_devices()[4]
    device.battery = Battery(10, BatteryState.CHARGING)
    assert battery_status_text(device) == ("Şarj oluyor", "success")
    device.connected = False
    assert battery_status_text(device)[0] == "Bağlantı yok"


def test_rows_are_reused_on_update(widget, service):
    panel = widget.panel
    row = panel.battery_rows["mock:kb0"]
    light = panel.light_rows["mock:gpu0"]
    devices = default_devices()
    kb = next(d for d in devices if d.native_id == "kb0")
    kb.battery = Battery(5, BatteryState.DISCHARGING)
    gpu = next(d for d in devices if d.native_id == "gpu0")
    for zone in gpu.zones:
        zone.colors = [Color.BLACK] * len(zone.colors)
    devices = [d for d in devices if d.native_id != "headset0"]
    service.publish(devices)

    assert panel.battery_rows["mock:kb0"] is row
    assert row.is_low
    assert panel.light_rows["mock:gpu0"] is light
    assert not light.is_on
    assert "mock:headset0" not in panel.battery_rows
    assert "mock:headset0" not in panel.light_rows


def test_empty_states(qtbot, settings):
    w = DesktopWidget(FakeService([]), settings)
    qtbot.addWidget(w)
    panel = w.panel
    assert panel.battery_empty.isVisibleTo(panel)
    assert panel.battery_empty.text() == "Kablosuz cihaz yok"
    assert panel.light_empty.isVisibleTo(panel)
    assert not panel.battery_rows and not panel.light_rows


def test_quick_swatch_calls_set_all(widget, service, qtbot):
    swatches = widget.panel.swatches
    qtbot.mouseClick(swatches[0], Qt.MouseButton.LeftButton)
    assert service.set_all_calls == [swatches[0].color]
    off = swatches[-1]
    assert off.is_off
    qtbot.mouseClick(off, Qt.MouseButton.LeftButton)
    assert service.set_all_calls[-1] == Color.BLACK


def test_settings_persist_and_restore(qtbot, service, settings):
    w = DesktopWidget(service, settings)
    qtbot.addWidget(w)
    w.set_pin_mode("top")
    w.set_opacity(0.8)
    w.set_size_mode("compact")
    w.move(QPoint(120, 140))
    w._cfg.position = w.pos()
    w._persist()

    restored = WidgetSettings.load(settings)
    assert restored.pin_mode == "top"
    assert restored.opacity == pytest.approx(0.8)
    assert restored.size_mode == "compact"
    assert restored.position == QPoint(120, 140)

    w2 = DesktopWidget(service, settings)
    qtbot.addWidget(w2)
    assert w2.pin_mode == "top"
    assert w2.opacity == pytest.approx(0.8)
    assert w2.size_mode == "compact"
    assert not w2.panel.wide_body.isVisibleTo(w2.panel)


def test_opacity_is_clamped(widget):
    widget.set_opacity(0.1)
    assert widget.opacity == pytest.approx(0.4)


def test_pin_mode_flags(widget):
    flags = widget.windowFlags()
    assert flags & Qt.WindowType.FramelessWindowHint
    assert flags & Qt.WindowType.Tool
    assert flags & Qt.WindowType.WindowStaysOnBottomHint
    widget.set_pin_mode("top")
    flags = widget.windowFlags()
    assert flags & Qt.WindowType.WindowStaysOnTopHint
    assert not flags & Qt.WindowType.WindowStaysOnBottomHint
    with pytest.raises(ValueError):
        widget.set_pin_mode("nowhere")


def test_pin_mode_keeps_visibility(widget, qtbot):
    events: list[bool] = []
    widget.visibilityToggled.connect(events.append)
    widget.show()
    widget.set_pin_mode("top")
    assert widget.isVisible()
    widget.hide()
    assert events == [True, False]


def test_menu_actions(widget, qtbot):
    menu = widget.build_menu()
    texts = [a.text() for a in menu.actions() if a.text()]
    assert texts[0] == "Uygulamayı aç"
    assert {"Sabitle", "Saydamlık", "Kompakt görünüm", "Gizle"} <= set(texts)
    with qtbot.waitSignal(widget.openAppRequested):
        menu.actions()[0].trigger()
    compact = next(a for a in menu.actions() if a.text() == "Kompakt görünüm")
    compact.trigger()
    assert widget.size_mode == "compact"


def test_snap_to_edges():
    area = QRect(0, 0, 1920, 1040)
    assert snap_to_edges(QPoint(10, 500), (300, 400), area) == QPoint(0, 500)
    assert snap_to_edges(QPoint(1610, 630), (300, 400), area) == QPoint(1620, 640)
    assert snap_to_edges(QPoint(500, 500), (300, 400), area) == QPoint(500, 500)
    # Gölge payı hesaba katılır
    assert snap_to_edges(QPoint(-5, 0), (300, 400), area, margin=16) == QPoint(-16, -16)


def test_preview_helpers():
    device = default_devices()[0]
    assert len(preview_colors(device)) > 16  # 13 LED -> degrade çubuk
    small = dataclasses.replace(default_devices()[3])
    assert preview_colors(small) == small.colors
    assert turkish_upper("Işıklar") == "IŞIKLAR"
    assert turkish_upper("Pil") == "PİL"
