from __future__ import annotations

import pytest

from justled.backends import MockBackend
from justled.core import BackendError, Color, Device, DeviceManager, DeviceType, Zone

RED = Color(255, 0, 0)


class FailingBackend(MockBackend):
    """Bağlanırken veya listelerken hata veren sahte arka uç."""

    name = "broken"

    def __init__(self, fail_connect: bool = True) -> None:
        super().__init__(devices=[])
        self.fail_connect = fail_connect

    def connect(self) -> None:
        if self.fail_connect:
            raise BackendError("bağlanamadı")
        super().connect()

    def list_devices(self) -> list[Device]:
        raise BackendError("listelenemedi")


class OtherBackend(MockBackend):
    name = "other"


@pytest.fixture
def manager() -> DeviceManager:
    m = DeviceManager()
    m.add_backend(MockBackend())
    return m


def test_duplicate_backend(manager: DeviceManager) -> None:
    with pytest.raises(ValueError):
        manager.add_backend(MockBackend())
    assert [b.name for b in manager.backends] == ["mock"]


def test_connect_all_captures_errors(manager: DeviceManager) -> None:
    manager.add_backend(FailingBackend())
    failures = manager.connect_all()
    assert list(failures) == ["broken"]
    assert isinstance(failures["broken"], BackendError)
    assert manager.backends[0].connected


def test_refresh_skips_failing_backend(manager: DeviceManager) -> None:
    manager.add_backend(FailingBackend(fail_connect=False))
    manager.connect_all()
    devices = manager.refresh()
    assert len(devices) == 7
    assert manager.devices == devices
    assert list(manager.last_errors) == ["broken"]


def test_get_and_wireless(manager: DeviceManager) -> None:
    manager.connect_all()
    manager.refresh()
    assert manager.get("mock:gpu0").type is DeviceType.GPU
    with pytest.raises(KeyError):
        manager.get("mock:yok")
    assert {d.native_id for d in manager.wireless_devices()} == {"kb0", "mouse0", "headset0"}


def test_set_color_routes_by_prefix(manager: DeviceManager) -> None:
    other = OtherBackend(
        devices=[Device("other", "gpu0", "X", DeviceType.GPU, zones=[Zone("z", [Color.BLACK])])]
    )
    manager.add_backend(other)
    manager.connect_all()
    manager.set_color("other:gpu0", RED)
    manager.refresh()
    assert manager.get("other:gpu0").primary_color == RED
    assert manager.get("mock:gpu0").primary_color != RED
    with pytest.raises(KeyError):
        manager.set_color("unknown:gpu0", RED)


def test_set_all(manager: DeviceManager) -> None:
    manager.connect_all()
    manager.set_all(RED)
    devices = manager.refresh()
    assert all(set(d.colors) == {RED} for d in devices)
    manager.disconnect_all()
    assert manager.devices == []
