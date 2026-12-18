from __future__ import annotations

import pytest

from justled.core import Battery, BatteryState, Color, Device, DeviceType, Zone

RED = Color(255, 0, 0)
BLUE = Color(0, 0, 255)


def _device(zones: list[Zone]) -> Device:
    return Device(backend="test", native_id="7", name="Dev", type=DeviceType.GPU, zones=zones)


def test_id_and_counts() -> None:
    dev = _device([Zone("a", [RED, RED]), Zone("b", [BLUE])])
    assert dev.id == "test:7"
    assert dev.led_count == 3
    assert dev.colors == [RED, RED, BLUE]


def test_primary_color() -> None:
    assert _device([Zone("a", [RED, BLUE]), Zone("b", [BLUE])]).primary_color == BLUE
    assert _device([]).primary_color == Color.BLACK


def test_is_off() -> None:
    assert _device([Zone("a", [Color.BLACK] * 3)]).is_off
    assert not _device([Zone("a", [Color.BLACK, RED])]).is_off


@pytest.mark.parametrize("level", [-1, 101])
def test_battery_validation(level: int) -> None:
    with pytest.raises(ValueError):
        Battery(level)


def test_battery_is_low() -> None:
    assert Battery(20, BatteryState.DISCHARGING).is_low
    assert not Battery(21, BatteryState.DISCHARGING).is_low
    assert not Battery(10, BatteryState.CHARGING).is_low
    assert not Battery(None).is_low
