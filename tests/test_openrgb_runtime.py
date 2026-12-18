"""OpenRGBRuntime testleri (gerçek işlem başlatılmaz)."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from justled import openrgb_runtime as rt
from justled.openrgb_runtime import OpenRGBRuntime, RuntimeState


class FakeProcess:
    def __init__(self, *, exit_code: int | None = None, stubborn: bool = False) -> None:
        self.pid = 4242
        self.exit_code = exit_code
        self.stubborn = stubborn
        self.terminated = False
        self.killed = False

    def poll(self) -> int | None:
        return self.exit_code

    def terminate(self) -> None:
        self.terminated = True
        if not self.stubborn:
            self.exit_code = 1

    def kill(self) -> None:
        self.killed = True
        self.exit_code = -9

    def wait(self, timeout: float | None = None) -> int:
        if self.exit_code is None:
            raise subprocess.TimeoutExpired("OpenRGB.exe", timeout or 0)
        return self.exit_code


class FakePopen:
    def __init__(self, process: FakeProcess | None = None, on_start=None) -> None:
        self.process = process or FakeProcess()
        self.calls: list[tuple[list[str], dict]] = []
        self.on_start = on_start

    def __call__(self, cmd, **kwargs):
        self.calls.append((cmd, kwargs))
        if self.on_start:
            self.on_start()
        return self.process


@pytest.fixture
def exe(tmp_path: Path) -> Path:
    path = tmp_path / "openrgb" / "OpenRGB.exe"
    path.parent.mkdir()
    path.write_bytes(b"")
    return path


def make_runtime(exe: Path, popen: FakePopen, monkeypatch, port_state: dict) -> OpenRGBRuntime:
    runtime = OpenRGBRuntime(port=6742, exe_path=exe, popen=popen, admin_check=lambda: False)
    monkeypatch.setattr(runtime, "is_server_running", lambda timeout=0.3: port_state["open"])
    return runtime


def test_find_order(tmp_path: Path):
    first, second, third = (tmp_path / n / "OpenRGB.exe" for n in ("a", "b", "c"))
    for p in (second, third):
        p.parent.mkdir()
        p.write_bytes(b"")
    runtime = OpenRGBRuntime(candidates=lambda: [first, second, third])
    assert runtime.find_executable() == second
    assert OpenRGBRuntime(candidates=lambda: [first]).find_executable() is None
    assert OpenRGBRuntime(exe_path=third).find_executable() == third


def test_default_candidates_frozen(monkeypatch, tmp_path: Path):
    monkeypatch.setattr(rt.sys, "frozen", True, raising=False)
    monkeypatch.setattr(rt.sys, "executable", str(tmp_path / "JustLED.exe"))
    candidates = rt._default_candidates()
    assert candidates[0] == tmp_path.resolve() / "openrgb" / "OpenRGB.exe"
    assert candidates[1].parts[-3:] == ("vendor", "openrgb", "OpenRGB.exe")


def test_already_running_does_not_start(exe, monkeypatch):
    popen = FakePopen()
    runtime = make_runtime(exe, popen, monkeypatch, {"open": True})
    status = runtime.ensure_running()
    assert status.state is RuntimeState.ALREADY_RUNNING and status.ok
    assert popen.calls == []
    runtime.stop()  # kendi işlemi yok → hiçbir şey yapmaz


def test_not_found(tmp_path, monkeypatch):
    runtime = OpenRGBRuntime(exe_path=tmp_path / "yok.exe", popen=FakePopen())
    monkeypatch.setattr(runtime, "is_server_running", lambda timeout=0.3: False)
    assert runtime.ensure_running().state is RuntimeState.NOT_FOUND


def test_start_and_poll_success(exe, monkeypatch):
    state = {"open": False}
    popen = FakePopen(on_start=lambda: state.update(open=True))
    runtime = make_runtime(exe, popen, monkeypatch, state)
    status = runtime.ensure_running(wait_s=2, poll_s=0.01)
    assert status.state is RuntimeState.STARTED
    assert status.needs_elevation_hint
    cmd, kwargs = popen.calls[0]
    assert cmd[0] == str(exe) and "--server" in cmd
    assert cmd[-2:] == ["--server-port", "6742"]
    assert kwargs["cwd"] == str(exe.parent)


def test_timeout_failed(exe, monkeypatch):
    runtime = make_runtime(exe, FakePopen(), monkeypatch, {"open": False})
    status = runtime.ensure_running(wait_s=0.05, poll_s=0.01)
    assert status.state is RuntimeState.FAILED and not status.ok
    assert "yanıt vermedi" in status.message


def test_process_exits_early(exe, monkeypatch):
    popen = FakePopen(FakeProcess(exit_code=3))
    runtime = make_runtime(exe, popen, monkeypatch, {"open": False})
    status = runtime.ensure_running(wait_s=1, poll_s=0.01)
    assert status.state is RuntimeState.FAILED and "kod 3" in status.message


def test_popen_error(exe, monkeypatch):
    def boom(*_a, **_k):
        raise OSError("erişim engellendi")

    runtime = OpenRGBRuntime(exe_path=exe, popen=boom)
    monkeypatch.setattr(runtime, "is_server_running", lambda timeout=0.3: False)
    assert runtime.ensure_running().state is RuntimeState.FAILED


def test_stop_only_own_process(exe, monkeypatch):
    state = {"open": False}
    process = FakeProcess()
    runtime = make_runtime(
        exe, FakePopen(process, lambda: state.update(open=True)), monkeypatch, state
    )
    runtime.ensure_running(wait_s=1, poll_s=0.01)
    runtime.stop()
    assert process.terminated and not process.killed
    assert runtime.process is None


def test_stop_kills_stubborn_process(exe, monkeypatch):
    monkeypatch.setattr(rt, "STOP_GRACE_S", 0.01)
    state = {"open": False}
    process = FakeProcess(stubborn=True)
    runtime = make_runtime(
        exe, FakePopen(process, lambda: state.update(open=True)), monkeypatch, state
    )
    runtime.ensure_running(wait_s=1, poll_s=0.01)
    runtime.stop()
    assert process.terminated and process.killed


def test_is_server_running_real_socket():
    import socket

    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()
        port = server.getsockname()[1]
        assert OpenRGBRuntime(port=port).is_server_running()
    assert not OpenRGBRuntime(port=port).is_server_running(timeout=0.1)
