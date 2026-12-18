"""Uygulama giriş noktası."""

from __future__ import annotations

import argparse
import logging
import os
import sys
import threading

from PySide6.QtCore import QObject, Qt, QTimer, Signal
from PySide6.QtWidgets import QApplication

from justled import APP_NAME, __version__
from justled.backends import MockBackend, OpenRGBBackend, WindowsBatteryBackend
from justled.core import DeviceManager
from justled.openrgb_runtime import OpenRGBRuntime, RuntimeState, RuntimeStatus
from justled.ui.device_service import DeviceService
from justled.ui.main_window import MainWindow
from justled.ui.theme import apply_theme

DEFAULT_OPENRGB_HOST = "127.0.0.1"
DEFAULT_OPENRGB_PORT = 6742
# OpenRGB portu açtıktan sonra donanım taraması birkaç saniye sürer; bir kez daha bağlan.
LATE_RECONNECT_MS = 8000

log = logging.getLogger(__name__)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Uygulama bayraklarını okur; Qt'nin kendi bayrakları yok sayılır."""
    parser = argparse.ArgumentParser(prog="justled", description=f"{APP_NAME} {__version__}")
    parser.add_argument("--demo", action="store_true", help="Sahte demo cihazlarla çalıştır")
    parser.add_argument("--openrgb-host", default=DEFAULT_OPENRGB_HOST)
    parser.add_argument("--openrgb-port", type=int, default=DEFAULT_OPENRGB_PORT)
    parser.add_argument(
        "--no-openrgb-autostart",
        action="store_true",
        help="Gömülü OpenRGB sunucusunu otomatik başlatma",
    )
    args, _unknown = parser.parse_known_args(argv)
    if os.environ.get("JUSTLED_DEMO", "").strip().lower() in {"1", "true", "yes", "on"}:
        args.demo = True
    return args


def build_manager(args: argparse.Namespace) -> DeviceManager:
    """Bayraklara göre arka uçları kurar."""
    manager = DeviceManager()
    if args.demo:
        manager.add_backend(MockBackend())
    else:
        manager.add_backend(OpenRGBBackend(args.openrgb_host, args.openrgb_port))
        manager.add_backend(WindowsBatteryBackend())
    return manager


class _RuntimeBridge(QObject):
    """İşçi iş parçacığındaki OpenRGB sonucunu ana iş parçacığına taşır."""

    finished = Signal(object)


def start_openrgb_runtime(
    args: argparse.Namespace, service: DeviceService, app: QApplication
) -> OpenRGBRuntime | None:
    """Gerekirse OpenRGB'yi arka planda başlatır; açılınca servisi yeniden bağlar."""
    if (
        args.demo
        or args.no_openrgb_autostart
        or args.openrgb_host not in ("127.0.0.1", "localhost")
    ):
        return None
    runtime = OpenRGBRuntime(port=args.openrgb_port)
    bridge = _RuntimeBridge(app)

    def on_finished(status: RuntimeStatus) -> None:
        log.info("OpenRGB: %s", status.message)
        if status.needs_elevation_hint:
            log.info("OpenRGB yönetici hakları olmadan başlatıldı")
        if status.state is RuntimeState.STARTED:
            service.reconnect()
            QTimer.singleShot(LATE_RECONNECT_MS, service.reconnect)

    bridge.finished.connect(on_finished, Qt.ConnectionType.QueuedConnection)
    threading.Thread(
        target=lambda: bridge.finished.emit(runtime.ensure_running()),
        name="JustLED-OpenRGB",
        daemon=True,
    ).start()
    app.aboutToQuit.connect(runtime.stop)
    return runtime


def create_app(argv: list[str] | None = None) -> QApplication:
    app = QApplication.instance() or QApplication(argv if argv is not None else sys.argv)
    app.setApplicationName(APP_NAME)
    app.setApplicationVersion(__version__)
    apply_theme(app)
    return app


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv if argv is None else argv)
    args = parse_args(argv[1:])
    app = create_app(argv)
    service = DeviceService(build_manager(args))
    window = MainWindow(service)
    app.aboutToQuit.connect(window.shutdown)
    app.aboutToQuit.connect(service.stop)
    start_openrgb_runtime(args, service, app)
    service.start()
    window.show()
    return app.exec()
