from __future__ import annotations

import pytest

from justled.backends import MockBackend
from justled.core import BackendError, Color, Device

GREEN = Color(0, 255, 0)


@pytest.fixture
def backend() -> MockBackend:
    b = MockBackend()
    b.connect()
    return b


def _get(backend: MockBackend, native_id: str) -> Device:
    return next(d for d in backend.list_devices() if d.native_id == native_id)


def test_requires_connection() -> None:
    b = MockBackend()
    with pytest.raises(BackendError):
        b.list_devices()
    b.connect()
    assert b.connected and b.list_devices()
    b.disconnect()
    assert not b.connected


def test_demo_devices(backend: MockBackend) -> None:
    devices = backend.list_devices()
    assert len(devices) == 7
    assert _get(backend, "mb0").led_count == 13
    assert _get(backend, "mouse0").battery.is_low
    assert backend.read_battery("kb0").level == 76


def test_set_color_all_zones(backend: MockBackend) -> None:
    backend.set_color("mb0", GREEN)
    assert set(_get(backend, "mb0").colors) == {GREEN}


def test_set_color_single_zone(backend: MockBackend) -> None:
    backend.set_color("mouse0", GREEN, zone_index=1)
    mouse = _get(backend, "mouse0")
    assert mouse.zones[1].colors == [GREEN]
    assert mouse.zones[0].colors != [GREEN]


def test_set_zone_colors_validation(backend: MockBackend) -> None:
    with pytest.raises(BackendError):
        backend.set_zone_colors("gpu0", 5, [GREEN])
    with pytest.raises(BackendError):
        backend.set_zone_colors("gpu0", 0, [GREEN])
    with pytest.raises(BackendError):
        backend.set_color("nope", GREEN)


def test_instances_do_not_share_state(backend: MockBackend) -> None:
    other = MockBackend()
    other.connect()
    backend.set_color("gpu0", GREEN)
    assert set(_get(other, "gpu0").colors) != {GREEN}
