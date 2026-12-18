from __future__ import annotations

import pytest

from justled.backends import MockBackend
from justled.core import Backend, BackendError, Color, Device, DeviceManager
from justled.ui.device_service import DeviceService

RED = Color(255, 0, 0)
BLUE = Color(0, 0, 255)


class CountingMock(MockBackend):
    """Bölge yazımlarını sayan sahte arka uç."""

    def __init__(self) -> None:
        super().__init__()
        self.writes: list[tuple[str, int, list[Color]]] = []

    def set_zone_colors(self, native_id: str, zone_index: int, colors: list[Color]) -> None:
        self.writes.append((native_id, zone_index, list(colors)))
        super().set_zone_colors(native_id, zone_index, colors)


class FailingBackend(Backend):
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


def make_service(*backends: Backend, threaded: bool = False) -> DeviceService:
    manager = DeviceManager()
    for backend in backends or (MockBackend(),):
        manager.add_backend(backend)
    return DeviceService(manager, threaded=threaded)


@pytest.fixture
def service(qtbot):
    svc = make_service()
    yield svc
    svc.stop()


def _fresh(svc: DeviceService, device_id: str) -> list[Color]:
    backend, native_id = svc.manager._route(device_id)
    return next(d for d in backend.list_devices() if d.native_id == native_id).colors


def test_start_emits_devices(qtbot):
    svc = make_service()
    with qtbot.waitSignal(svc.devicesChanged) as blocker:
        svc.start()
    assert len(blocker.args[0]) == 7
    assert len(svc.devices()) == 7
    assert svc.device("mock:kb0").name == "G915 Wireless"
    assert svc.device("nope") is None
    assert svc.errors() == {}
    assert svc.is_ready()
    svc.stop()


def test_set_color_updates_snapshot_and_backend(service):
    service.start()
    old = service.device("mock:gpu0")
    service.set_color("mock:gpu0", RED)
    new = service.device("mock:gpu0")
    assert new is not old
    assert set(new.colors) == {RED}
    assert set(_fresh(service, "mock:gpu0")) == {RED}


def test_set_color_zone(service):
    service.start()
    service.set_color("mock:mouse0", RED, zone_index=1)
    assert _fresh(service, "mock:mouse0")[1] == RED
    assert _fresh(service, "mock:mouse0")[0] != RED
    assert service.device("mock:mouse0").zones[1].colors == [RED]


def test_set_all(service):
    service.start()
    service.set_all(BLUE)
    for device in service.devices():
        assert set(device.colors) == {BLUE}
        assert set(_fresh(service, device.id)) == {BLUE}


def test_devices_changed_is_throttled(service, qtbot):
    service.start()
    with qtbot.waitSignal(service.devicesChanged, timeout=1000) as blocker:
        service.set_color("mock:gpu0", RED)
    assert set(next(d for d in blocker.args[0] if d.id == "mock:gpu0").colors) == {RED}


def test_errors_for_failing_backend(qtbot):
    svc = make_service(MockBackend(), FailingBackend())
    with qtbot.waitSignal(svc.errorsChanged) as blocker:
        svc.start()
    assert "openrgb" in blocker.args[0]
    assert "bağlanılamadı" in svc.errors()["openrgb"]
    assert len(svc.devices()) == 7
    svc.stop()


def test_set_zone_colors_coalesces(qtbot):
    backend = CountingMock()
    svc = make_service(backend)
    svc.start()
    for step in range(10):
        svc.set_zone_colors("mock:dram0", 0, [Color(step, 0, 0)] * 8)
    assert backend.writes == []  # henüz gönderilmedi; aynı olay döngüsünde birleşir
    svc.process_pending()
    assert backend.writes == [("dram0", 0, [Color(9, 0, 0)] * 8)]
    assert svc.device("mock:dram0").colors == [Color(9, 0, 0)] * 8
    svc.stop()


def test_set_frame_batch(qtbot):
    backend = CountingMock()
    svc = make_service(backend)
    svc.start()
    svc.set_frame({("mock:dram0", 0): [RED] * 8, ("mock:gpu0", 0): [BLUE] * 6})
    svc.set_frame({("mock:dram0", 0): [BLUE] * 8})
    qtbot.waitUntil(lambda: len(backend.writes) == 2, timeout=1000)
    assert ("dram0", 0, [BLUE] * 8) in backend.writes
    assert ("gpu0", 0, [BLUE] * 6) in backend.writes
    svc.stop()


def test_set_all_drops_pending_frames(qtbot):
    backend = CountingMock()
    svc = make_service(backend)
    svc.start()
    svc.set_zone_colors("mock:dram0", 0, [RED] * 8)
    svc.set_all(BLUE)
    svc.process_pending()
    assert set(_fresh(svc, "mock:dram0")) == {BLUE}
    svc.stop()


def test_reconnect_and_refresh(service, qtbot):
    service.start()
    with qtbot.waitSignal(service.devicesChanged):
        service.reconnect()
    with qtbot.waitSignal(service.devicesChanged):
        service.refresh()
    assert len(service.devices()) == 7


def test_threaded_smoke(qtbot):
    svc = make_service(CountingMock(), threaded=True)
    try:
        with qtbot.waitSignal(svc.devicesChanged, timeout=3000) as blocker:
            svc.start()
        assert len(blocker.args[0]) == 7
        busy = []
        svc.busyChanged.connect(busy.append)
        svc.set_color("mock:gpu0", RED)
        qtbot.waitUntil(lambda: set(_fresh(svc, "mock:gpu0")) == {RED}, timeout=3000)
        with qtbot.waitSignal(svc.devicesChanged, timeout=3000):
            svc.refresh()
        qtbot.waitUntil(lambda: True in busy and busy[-1] is False, timeout=3000)
    finally:
        svc.stop()
    assert not svc.manager.backends[0].connected
