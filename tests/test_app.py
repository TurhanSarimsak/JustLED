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
