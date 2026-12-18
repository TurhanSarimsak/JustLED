"""WindowsBatteryBackend testleri (sahte sağlayıcı ile, her platformda çalışır)."""

from __future__ import annotations

import sys

import pytest

from justled.backends.windows_battery import (
    BatteryRecord,
    WindowsBatteryBackend,
    battery_from_record,
    guess_device_type,
)
from justled.core import BackendError, Battery, BatteryState, Color, DeviceType


def _backend(records: list[BatteryRecord]) -> WindowsBatteryBackend:
    backend = WindowsBatteryBackend(provider=lambda: list(records))
    backend.connect()
    return backend


def test_record_to_device() -> None:
    record = BatteryRecord(
        native_id="{abc}",
        name="MX Master 3",
        level=64,
        connected=False,
        vendor="Logitech",
    )
    (device,) = _backend([record]).list_devices()
    assert device.backend == "winbattery"
    assert device.native_id == "{abc}"
    assert device.id == "winbattery:{abc}"
    assert device.name == "MX Master 3"
    assert device.vendor == "Logitech"
    assert device.type is DeviceType.MOUSE
    assert device.zones == []
    assert device.wireless is True
    assert device.connected is False
    assert device.battery == Battery(64, BatteryState.UNKNOWN)


def test_empty_provider_returns_empty_list() -> None:
    assert _backend([]).list_devices() == []


def test_no_leds() -> None:
    backend = _backend([BatteryRecord("x", "Buds", 50)])
    with pytest.raises(BackendError, match="LED yok"):
        backend.set_zone_colors("x", 0, [Color.BLACK])
    with pytest.raises(BackendError):
        backend.set_color("x", Color.BLACK, zone_index=0)


def test_read_battery() -> None:
    backend = _backend([BatteryRecord("a", "Pad", 30, charging=True)])
    assert backend.read_battery("a") == Battery(30, BatteryState.CHARGING)
    assert backend.read_battery("missing") is None


def test_requires_connect() -> None:
    backend = WindowsBatteryBackend(provider=lambda: [])
    assert backend.supports_battery is True
    assert not backend.connected
    with pytest.raises(BackendError):
        backend.list_devices()
    backend.connect()
    assert backend.connected
    backend.disconnect()
    assert not backend.connected


def test_os_error_becomes_backend_error() -> None:
    def broken() -> list[BatteryRecord]:
        raise OSError("boom")

    backend = WindowsBatteryBackend(provider=broken)
    backend.connect()
    with pytest.raises(BackendError, match="boom"):
        backend.list_devices()


@pytest.mark.parametrize(
    ("level", "charging", "expected"),
    [
        (50, None, Battery(50, BatteryState.UNKNOWN)),
        (50, True, Battery(50, BatteryState.CHARGING)),
        (100, True, Battery(100, BatteryState.FULL)),
        (20, False, Battery(20, BatteryState.DISCHARGING)),
        (None, None, None),
        (150, None, None),
    ],
)
def test_state_mapping(level: int | None, charging: bool | None, expected: Battery | None) -> None:
    assert battery_from_record(BatteryRecord("x", "x", level, charging=charging)) == expected


@pytest.mark.parametrize(
    ("record", "expected"),
    [
        # Class of Device: Peripheral/pointing, Peripheral/keyboard, gamepad, headset, speaker
        (BatteryRecord("1", "Device", 1, class_of_device=0x002580), DeviceType.MOUSE),
        (BatteryRecord("2", "Device", 1, class_of_device=0x002540), DeviceType.KEYBOARD),
        (BatteryRecord("3", "Device", 1, class_of_device=0x002508), DeviceType.GAMEPAD),
        (BatteryRecord("4", "Device", 1, class_of_device=0x240404), DeviceType.HEADSET),
        (BatteryRecord("5", "Device", 1, class_of_device=0x240414), DeviceType.SPEAKER),
        # LE Appearance: HID mouse (0x03C2), keyboard (0x03C1), earbud (0x0941)
        (BatteryRecord("6", "Device", 1, appearance=0x03C2), DeviceType.MOUSE),
        (BatteryRecord("7", "Device", 1, appearance=0x03C1), DeviceType.KEYBOARD),
        (BatteryRecord("8", "Device", 1, appearance=0x0941), DeviceType.HEADSET),
        # Ad
        (BatteryRecord("9", "Xbox Wireless Controller", 1), DeviceType.GAMEPAD),
        (BatteryRecord("10", "Galaxy Buds2 Pro", 1), DeviceType.HEADSET),
        (BatteryRecord("11", "Logitech K380 Keyboard", 1), DeviceType.KEYBOARD),
        # Sınıf GUID'i (fare + klavye koleksiyonu -> fare)
        (
            BatteryRecord(
                "12",
                "G305",
                1,
                class_guids=(
                    "{4D36E96B-E325-11CE-BFC1-08002BE10318}",
                    "{4d36e96f-e325-11ce-bfc1-08002be10318}",
                ),
            ),
            DeviceType.MOUSE,
        ),
        # Alt düğüm adları
        (
            BatteryRecord("13", "WH-X", 1, hint_names=("WH-X Hands-Free AG",)),
            DeviceType.HEADSET,
        ),
        (BatteryRecord("14", "Thing", 1), DeviceType.OTHER),
    ],
)
def test_guess_device_type(record: BatteryRecord, expected: DeviceType) -> None:
    assert guess_device_type(record) is expected


def test_cod_wins_over_name() -> None:
    record = BatteryRecord("x", "Funny Mouse", 1, class_of_device=0x002540)
    assert guess_device_type(record) is DeviceType.KEYBOARD


@pytest.mark.skipif(sys.platform != "win32", reason="Yalnızca Windows")
def test_real_provider_does_not_crash() -> None:
    backend = WindowsBatteryBackend()
    backend.connect()
    devices = backend.list_devices()
    assert all(d.wireless and d.zones == [] for d in devices)
