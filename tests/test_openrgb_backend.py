"""OpenRGBBackend testleri (gerçek sunucu olmadan sahte istemciyle)."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest
from openrgb.utils import DeviceType as ORGBDeviceType
from openrgb.utils import OpenRGBDisconnected, RGBColor

from justled.backends.openrgb_backend import OpenRGBBackend, map_device_type
from justled.core import BackendError, Color, DeviceType


class FakeZone:
    def __init__(self, name: str, colors: list[RGBColor]) -> None:
        self.name = name
        self.colors = colors
        self.calls: list[tuple[list[RGBColor], bool]] = []
        self.fail: Exception | None = None

    def set_colors(self, colors: list[RGBColor], fast: bool = False) -> None:
        if self.fail is not None:
            raise self.fail
        self.calls.append((colors, fast))
        self.colors = list(colors)


class FakeDevice:
    def __init__(self, name: str, dev_type: ORGBDeviceType, zones: list[FakeZone], vendor):
        self.name = name
        self.type = dev_type
        self.zones = zones
        self.metadata = SimpleNamespace(vendor=vendor, serial="", location="")
        self.custom_mode_calls = 0

    def set_custom_mode(self) -> None:
        self.custom_mode_calls += 1


class FakeClient:
    def __init__(self, devices: list[FakeDevice]) -> None:
        self.devices = devices
        self.disconnected = False
        self.updates = 0

    def disconnect(self) -> None:
        self.disconnected = True

    def update(self) -> None:
        self.updates += 1


def make_client() -> FakeClient:
    red = RGBColor(255, 0, 0)
    return FakeClient(
        [
            FakeDevice(
                "B650 Board",
                ORGBDeviceType.MOTHERBOARD,
                [FakeZone("Logo", [red]), FakeZone("Empty", [])],
                "ASUS",
            ),
            FakeDevice("G502", ORGBDeviceType.MOUSE, [FakeZone("Logo", [red, red])], None),
        ]
    )


@pytest.fixture
def client() -> FakeClient:
    return make_client()


@pytest.fixture
def backend(client: FakeClient) -> OpenRGBBackend:
    calls: list[Any] = []

    def factory(host: str, port: int, name: str) -> FakeClient:
        calls.append((host, port, name))
        return client

    b = OpenRGBBackend(client_factory=factory)
    b.factory_calls = calls  # type: ignore[attr-defined]
    b.connect()
    return b


@pytest.mark.parametrize(
    ("orgb", "expected"),
    [
        (ORGBDeviceType.MOTHERBOARD, DeviceType.MOTHERBOARD),
        (ORGBDeviceType.DRAM, DeviceType.DRAM),
        (ORGBDeviceType.GPU, DeviceType.GPU),
        (ORGBDeviceType.KEYBOARD, DeviceType.KEYBOARD),
        (ORGBDeviceType.MOUSE, DeviceType.MOUSE),
        (ORGBDeviceType.HEADSET_STAND, DeviceType.HEADSET_STAND),
        (ORGBDeviceType.LIGHT, DeviceType.LIGHT),
        (ORGBDeviceType.SPEAKER, DeviceType.SPEAKER),
        (ORGBDeviceType.KEYPAD, DeviceType.KEYBOARD),
        (ORGBDeviceType.CASE, DeviceType.OTHER),
        (ORGBDeviceType.UNKNOWN, DeviceType.OTHER),
        (999, DeviceType.OTHER),
        (None, DeviceType.OTHER),
    ],
)
def test_map_device_type(orgb: Any, expected: DeviceType) -> None:
    assert map_device_type(orgb) is expected


def test_connect_passes_params(backend: OpenRGBBackend) -> None:
    assert backend.connected
    assert backend.factory_calls == [("127.0.0.1", 6742, "JustLED")]  # type: ignore[attr-defined]


def test_list_devices_converts(backend: OpenRGBBackend) -> None:
    devices = backend.list_devices()
    assert [d.id for d in devices] == ["openrgb:0", "openrgb:1"]
    board, mouse = devices
    assert board.name == "B650 Board"
    assert board.type is DeviceType.MOTHERBOARD
    assert board.vendor == "ASUS"
    assert [z.name for z in board.zones] == ["Logo", "Empty"]
    assert board.zones[0].colors == [Color(255, 0, 0)]
    assert board.zones[1].led_count == 0
    assert mouse.vendor == ""
    assert mouse.led_count == 2


def test_set_zone_colors_converts_and_sets_custom_mode(
    backend: OpenRGBBackend, client: FakeClient
) -> None:
    backend.set_zone_colors("1", 0, [Color(1, 2, 3), Color(4, 5, 6)])
    zone = client.devices[1].zones[0]
    assert zone.calls == [([RGBColor(1, 2, 3), RGBColor(4, 5, 6)], False)]
    assert client.devices[1].custom_mode_calls == 1
    backend.set_zone_colors("1", 0, [Color(0, 0, 0)] * 2)
    assert client.devices[1].custom_mode_calls == 1  # yalnızca bir kez
    assert backend.list_devices()[1].zones[0].colors == [Color.BLACK, Color.BLACK]


def test_set_color_whole_device_skips_empty_zone(
    backend: OpenRGBBackend, client: FakeClient
) -> None:
    backend.set_color("0", Color(0, 255, 0))
    assert client.devices[0].zones[0].calls == [([RGBColor(0, 255, 0)], False)]
    assert client.devices[0].zones[1].calls == []


def test_set_zone_colors_errors(backend: OpenRGBBackend, client: FakeClient) -> None:
    with pytest.raises(BackendError):
        backend.set_zone_colors("9", 0, [])
    with pytest.raises(BackendError):
        backend.set_zone_colors("abc", 0, [])
    with pytest.raises(BackendError):
        backend.set_zone_colors("0", 5, [])
    with pytest.raises(BackendError):
        backend.set_zone_colors("0", 0, [Color.WHITE] * 3)


def test_disconnect_during_set_marks_disconnected(
    backend: OpenRGBBackend, client: FakeClient
) -> None:
    client.devices[0].zones[0].fail = OpenRGBDisconnected("gone")
    with pytest.raises(BackendError, match="koptu"):
        backend.set_zone_colors("0", 0, [Color.WHITE])
    assert not backend.connected


def test_connection_refused_becomes_backend_error() -> None:
    def factory(host: str, port: int, name: str) -> Any:
        raise ConnectionRefusedError("refused")

    backend = OpenRGBBackend(host="10.0.0.5", port=1234, client_factory=factory)
    with pytest.raises(BackendError, match=r"10\.0\.0\.5:1234.*SDK Server"):
        backend.connect()
    assert not backend.connected


def test_timeout_becomes_backend_error() -> None:
    def factory(host: str, port: int, name: str) -> Any:
        raise TimeoutError("timed out")

    with pytest.raises(BackendError, match="bağlanılamadı"):
        OpenRGBBackend(client_factory=factory).connect()


def test_list_devices_when_disconnected_raises() -> None:
    backend = OpenRGBBackend(client_factory=lambda h, p, n: make_client())
    with pytest.raises(BackendError):
        backend.list_devices()


def test_disconnect_and_rescan(backend: OpenRGBBackend, client: FakeClient) -> None:
    backend.rescan()
    assert client.updates == 1
    backend.disconnect()
    assert client.disconnected
    assert not backend.connected
    backend.disconnect()  # ikinci çağrı sorunsuz


def test_real_client_unreachable_port() -> None:
    """Gerçek kütüphane: kapalı porta bağlanma BackendError vermeli."""
    backend = OpenRGBBackend(host="127.0.0.1", port=1)
    with pytest.raises(BackendError):
        backend.connect()
