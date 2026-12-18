from PySide6.QtWidgets import QApplication

import justled
from justled.app import build_manager, parse_args
from justled.backends import MockBackend
from justled.core import DeviceManager
from justled.ui.device_service import DeviceService
from justled.ui.main_window import PAGES, MainWindow


def test_version():
    assert justled.__version__


def make_window(qtbot) -> tuple[MainWindow, DeviceService]:
    manager = DeviceManager()
    manager.add_backend(MockBackend())
    service = DeviceService(manager, threaded=False)
    window = MainWindow(service)
    qtbot.addWidget(window)
    return window, service


def test_main_window_navigation(qtbot):
    window, service = make_window(qtbot)
    service.start()

    assert window.pages.count() == len(PAGES)
    assert window.pages.currentIndex() == 0
    assert window.pages.currentWidget() is window.devices_page

    window.nav_group.button(2).click()
    assert window.pages.currentIndex() == 2
    service.stop()


def test_status_line(qtbot):
    window, service = make_window(qtbot)
    assert "Bağlanıyor" in window.status_text
    service.start()
    assert "Demo modu" in window.status_text
    service.stop()


def test_parse_args_and_manager(monkeypatch):
    monkeypatch.delenv("JUSTLED_DEMO", raising=False)
    args = parse_args(["--openrgb-host", "10.0.0.2", "--openrgb-port", "7000"])
    assert not args.demo
    names = [b.name for b in build_manager(args).backends]
    assert names == ["openrgb", "winbattery"]
    assert build_manager(args).backends[0].port == 7000

    assert [b.name for b in build_manager(parse_args(["--demo"])).backends] == ["mock"]
    monkeypatch.setenv("JUSTLED_DEMO", "1")
    assert parse_args([]).demo


def test_pages_wired_and_shutdown(qtbot):
    from justled.ui.pages import EffectsPage, WidgetPage

    window, service = make_window(qtbot)
    service.start()
    assert isinstance(window.pages.widget(1), EffectsPage)
    assert isinstance(window.pages.widget(2), WidgetPage)
    window.effects_page.start()
    window.shutdown()
    assert not window.effects_page.is_running
    service.stop()


def test_openrgb_autostart_skipped(qtbot, monkeypatch):
    from justled.app import start_openrgb_runtime

    monkeypatch.delenv("JUSTLED_DEMO", raising=False)
    _window, service = make_window(qtbot)
    app = QApplication.instance()
    assert parse_args(["--no-openrgb-autostart"]).no_openrgb_autostart
    for argv in (["--demo"], ["--no-openrgb-autostart"], ["--openrgb-host", "10.0.0.2"]):
        assert start_openrgb_runtime(parse_args(argv), service, app) is None


def test_openrgb_autostart_reconnects(qtbot, monkeypatch):
    from justled import app as app_module
    from justled.openrgb_runtime import RuntimeState, RuntimeStatus

    monkeypatch.delenv("JUSTLED_DEMO", raising=False)
    monkeypatch.setattr(
        app_module.OpenRGBRuntime,
        "ensure_running",
        lambda self, wait_s=10: RuntimeStatus(RuntimeState.STARTED, "ok"),
    )
    _window, service = make_window(qtbot)
    calls = []
    monkeypatch.setattr(service, "reconnect", lambda: calls.append(1))
    runtime = app_module.start_openrgb_runtime(parse_args([]), service, QApplication.instance())
    assert runtime is not None
    qtbot.waitUntil(lambda: bool(calls), timeout=2000)
