"""Gömülü OpenRGB sunucusunu bulur, gerekirse gizli başlatır ve kapatır (Qt'siz)."""

from __future__ import annotations

import ctypes
import enum
import logging
import os
import socket
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

log = logging.getLogger(__name__)

EXE_NAME = "OpenRGB.exe"
DEFAULT_PORT = 6742
HOST = "127.0.0.1"
STOP_GRACE_S = 3.0

# OpenRGB 1.1: --server GUI'siz (headless) SDK sunucusu açar; --noautoconnect
# başka bir yerel sunucuya istemci olarak bağlanmayı engeller.
SERVER_ARGS = ("--server", "--noautoconnect")

_CREATE_NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
_CREATE_NEW_PROCESS_GROUP = getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)

ELEVATION_HINT = (
    "OpenRGB yönetici olmadan çalışıyor; RAM ve anakart RGB'si görünmeyebilir. "
    "Tüm cihazlar için JustLED'i yönetici olarak açın veya OpenRGB hizmetini kurun."
)


class RuntimeState(enum.Enum):
    """ensure_running() sonucu."""

    ALREADY_RUNNING = "already_running"
    STARTED = "started"
    NOT_FOUND = "not_found"
    FAILED = "failed"


@dataclass(frozen=True)
class RuntimeStatus:
    """OpenRGB sunucusunun durumu ve kullanıcıya gösterilecek mesaj."""

    state: RuntimeState
    message: str = ""
    needs_elevation_hint: bool = False

    @property
    def ok(self) -> bool:
        return self.state in (RuntimeState.ALREADY_RUNNING, RuntimeState.STARTED)


def is_admin() -> bool:
    """İşlem yönetici haklarıyla çalışıyorsa True."""
    if sys.platform != "win32":
        return hasattr(os, "geteuid") and os.geteuid() == 0
    try:
        return bool(ctypes.windll.shell32.IsUserAnAdmin())
    except (AttributeError, OSError):
        return False


def _default_candidates() -> list[Path]:
    """OpenRGB.exe için aranacak yollar (öncelik sırasıyla)."""
    candidates: list[Path] = []
    if getattr(sys, "frozen", False):
        candidates.append(Path(sys.executable).resolve().parent / "openrgb" / EXE_NAME)
    repo_root = Path(__file__).resolve().parents[2]
    candidates.append(repo_root / "vendor" / "openrgb" / EXE_NAME)
    for env in ("ProgramFiles", "ProgramFiles(x86)", "ProgramW6432"):
        base = os.environ.get(env)
        if base:
            candidates.append(Path(base) / "OpenRGB" / EXE_NAME)
    local = os.environ.get("LOCALAPPDATA")
    if local:
        candidates.append(Path(local) / "Programs" / "OpenRGB" / EXE_NAME)
    return candidates


class OpenRGBRuntime:
    """OpenRGB SDK sunucusunun yaşam döngüsünü yönetir.

    Yalnızca kendi başlattığı işlemi durdurur; kullanıcının ya da hizmetin
    çalıştırdığı OpenRGB'ye dokunmaz.
    """

    def __init__(
        self,
        port: int = DEFAULT_PORT,
        exe_path: Path | None = None,
        *,
        popen: Callable[..., subprocess.Popen] = subprocess.Popen,
        candidates: Callable[[], list[Path]] = _default_candidates,
        admin_check: Callable[[], bool] = is_admin,
    ) -> None:
        self.port = port
        self._exe_path = exe_path
        self._popen = popen
        self._candidates = candidates
        self._admin_check = admin_check
        self._process: subprocess.Popen | None = None
        self._lock = threading.Lock()

    @property
    def process(self) -> subprocess.Popen | None:
        return self._process

    def find_executable(self) -> Path | None:
        """Paketlenmiş → vendor/ → kurulu OpenRGB sırasıyla arar."""
        if self._exe_path is not None:
            return self._exe_path if self._exe_path.is_file() else None
        return next((p for p in self._candidates() if p.is_file()), None)

    def is_server_running(self, timeout: float = 0.3) -> bool:
        """127.0.0.1:port'a TCP bağlantısı kurulabiliyorsa True."""
        try:
            with socket.create_connection((HOST, self.port), timeout=timeout):
                return True
        except OSError:
            return False

    def ensure_running(self, wait_s: float = 10.0, poll_s: float = 0.25) -> RuntimeStatus:
        """Sunucu kapalıysa gizlice başlatır ve port açılana kadar bekler (engelleyici)."""
        if self.is_server_running():
            return RuntimeStatus(RuntimeState.ALREADY_RUNNING, "OpenRGB zaten çalışıyor")
        exe = self.find_executable()
        if exe is None:
            return RuntimeStatus(RuntimeState.NOT_FOUND, "OpenRGB bulunamadı")

        hint = not self._admin_check()
        with self._lock:
            if self._process is None or self._process.poll() is not None:
                try:
                    self._process = self._popen(
                        [str(exe), *SERVER_ARGS, "--server-port", str(self.port)],
                        cwd=str(exe.parent),
                        stdin=subprocess.DEVNULL,
                        stdout=subprocess.DEVNULL,
                        stderr=subprocess.DEVNULL,
                        creationflags=_CREATE_NO_WINDOW | _CREATE_NEW_PROCESS_GROUP,
                        close_fds=True,
                    )
                except OSError as exc:
                    log.warning("OpenRGB başlatılamadı: %s", exc)
                    return RuntimeStatus(RuntimeState.FAILED, f"OpenRGB başlatılamadı: {exc}")
            process = self._process
        log.info("OpenRGB başlatıldı (pid %s): %s", getattr(process, "pid", "?"), exe)

        deadline = time.monotonic() + wait_s
        while time.monotonic() < deadline:
            if self.is_server_running():
                return RuntimeStatus(RuntimeState.STARTED, "OpenRGB başlatıldı", hint)
            code = process.poll()
            if code is not None:
                return RuntimeStatus(
                    RuntimeState.FAILED, f"OpenRGB beklenmedik şekilde kapandı (kod {code})", hint
                )
            time.sleep(poll_s)
        return RuntimeStatus(
            RuntimeState.FAILED, f"OpenRGB {wait_s:g} sn içinde yanıt vermedi", hint
        )

    def stop(self) -> None:
        """Yalnızca bu nesnenin başlattığı OpenRGB'yi kapatır (önce nazikçe)."""
        with self._lock:
            process, self._process = self._process, None
        if process is None or process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=STOP_GRACE_S)
        except subprocess.TimeoutExpired:
            process.kill()
            try:
                process.wait(timeout=STOP_GRACE_S)
            except subprocess.TimeoutExpired:
                log.warning("OpenRGB işlemi (pid %s) kapanmadı", process.pid)
