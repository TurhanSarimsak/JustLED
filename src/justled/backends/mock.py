"""Donanımsız geliştirme için bellek içi sahte arka uç."""

from __future__ import annotations

import copy

from justled.core.backend import Backend, BackendError
from justled.core.color import Color
from justled.core.models import Battery, BatteryState, Device, DeviceType, Zone


def _rainbow(count: int, offset: float = 0.0) -> list[Color]:
    """Sayı kadar LED için gökkuşağı renkleri üretir."""
    return [Color.from_hsv(offset + 360 * i / count, 1.0, 1.0) for i in range(count)]


def _device(
    native_id: str,
    name: str,
    device_type: DeviceType,
    vendor: str,
    zones: list[Zone],
    battery: Battery | None = None,
) -> Device:
    return Device(
        backend=MockBackend.name,
        native_id=native_id,
        name=name,
        type=device_type,
        vendor=vendor,
        zones=zones,
        battery=battery,
        wireless=battery is not None,
    )


def default_devices() -> list[Device]:
    """Demo cihaz listesi (her çağrıda yeni kopya)."""
    cyan = Color.from_hex("#00e5ff")
    purple = Color.from_hex("#8a2be2")
    return [
        _device(
            "mb0",
            "ROG STRIX B650-A",
            DeviceType.MOTHERBOARD,
            "ASUS",
            [Zone("Logo", [Color.from_hex("#ff0040")]), Zone("ARGB Header", _rainbow(12))],
        ),
        _device(
            "dram0", "Trident Z5 RGB #1", DeviceType.DRAM, "G.Skill", [Zone("LEDs", [purple] * 8)]
        ),
        _device(
            "dram1", "Trident Z5 RGB #2", DeviceType.DRAM, "G.Skill", [Zone("LEDs", [purple] * 8)]
        ),
        _device("gpu0", "GeForce RTX 4070", DeviceType.GPU, "MSI", [Zone("Logo", [cyan] * 6)]),
        _device(
            "kb0",
            "G915 Wireless",
            DeviceType.KEYBOARD,
            "Logitech",
            [Zone("Keys", [Color.from_hex("#ff8c00")] * 104)],
            Battery(76, BatteryState.DISCHARGING),
        ),
        _device(
            "mouse0",
            "G502 X Lightspeed",
            DeviceType.MOUSE,
            "Logitech",
            [Zone("Logo", [Color.from_hex("#00ff7f")]), Zone("Scroll", [cyan])],
            Battery(18, BatteryState.DISCHARGING),
        ),
        _device(
            "headset0",
            "Arctis Nova 7",
            DeviceType.HEADSET,
            "SteelSeries",
            [Zone("Earcups", [Color.from_hex("#1e90ff")] * 2)],
            Battery(100, BatteryState.FULL),
        ),
    ]


class MockBackend(Backend):
    """Gerçek donanım olmadan arayüz geliştirmek için sahte arka uç."""

    name = "mock"
    supports_battery = True

    def __init__(self, devices: list[Device] | None = None) -> None:
        source = default_devices() if devices is None else devices
        self._devices: dict[str, Device] = {d.native_id: copy.deepcopy(d) for d in source}
        self._connected = False

    def connect(self) -> None:
        self._connected = True

    def disconnect(self) -> None:
        self._connected = False

    @property
    def connected(self) -> bool:
        return self._connected

    def _require_connected(self) -> None:
        if not self._connected:
            raise BackendError("Mock arka ucu bağlı değil")

    def _device_of(self, native_id: str) -> Device:
        self._require_connected()
        try:
            return self._devices[native_id]
        except KeyError:
            raise BackendError(f"Cihaz bulunamadı: {native_id}") from None

    def list_devices(self) -> list[Device]:
        """Cihazların kopyalarını döndürür; dışarıdan değişiklik iç durumu bozmaz."""
        self._require_connected()
        return [copy.deepcopy(d) for d in self._devices.values()]

    def set_zone_colors(self, native_id: str, zone_index: int, colors: list[Color]) -> None:
        device = self._device_of(native_id)
        if not 0 <= zone_index < len(device.zones):
            raise BackendError(f"Geçersiz bölge: {zone_index}")
        zone = device.zones[zone_index]
        if len(colors) != zone.led_count:
            raise BackendError(f"{zone.led_count} renk bekleniyordu, {len(colors)} geldi")
        zone.colors = list(colors)

    def read_battery(self, native_id: str) -> Battery | None:
        return self._device_of(native_id).battery
