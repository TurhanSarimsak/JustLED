"""Widget ayar sayfası testleri."""

from __future__ import annotations

import pytest
from PySide6.QtCore import QObject, QSettings, Signal

from justled.backends.mock import default_devices
from justled.core import Color, Device
from justled.ui.pages.widget_page import WidgetPage
from justled.widget import DesktopWidget, WidgetSettings


class FakeService(QObject):
    """DeviceService yüzeyini taklit eden sahte servis."""

    devicesChanged = Signal(list)  # noqa: N815
    errorsChanged = Signal(dict)  # noqa: N815
    busyChanged = Signal(bool)  # noqa: N815

    def __init__(self) -> None:
        super().__init__()
        self._devices = default_devices()

    def devices(self) -> list[Device]:
        return list(self._devices)

    def set_all(self, color: Color) -> None:
        pass


@pytest.fixture
def settings(tmp_path) -> QSettings:
    return QSettings(str(tmp_path / "widget.ini"), QSettings.Format.IniFormat)


def _close(page: WidgetPage) -> None:
    if page.desktop_widget is not None:
        page.desktop_widget.hide()
        page.desktop_widget.deleteLater()


def test_toggle_creates_and_shows_widget(qtbot, settings):
    page = WidgetPage(FakeService(), settings=settings)
    qtbot.addWidget(page)
    assert page.desktop_widget is None
    created: list[object] = []
    page.widgetCreated.connect(created.append)

    page.visible_toggle.setChecked(True)
    widget = page.desktop_widget
    assert widget is not None and widget.isVisible()
    assert created == [widget]
    assert WidgetSettings.load(settings).visible

    page.visible_toggle.setChecked(False)
    assert not widget.isVisible()
    assert not WidgetSettings.load(settings).visible
    _close(page)


def test_widget_hide_updates_toggle(qtbot, settings):
    service = FakeService()
    widget = DesktopWidget(service, settings)
    qtbot.addWidget(widget)
    page = WidgetPage(service, widget)
    qtbot.addWidget(page)
    widget.show()
    assert page.visible_toggle.isChecked()
    widget.hide()
    assert not page.visible_toggle.isChecked()


def test_controls_apply_to_widget(qtbot, settings):
    service = FakeService()
    widget = DesktopWidget(service, settings)
    qtbot.addWidget(widget)
    page = WidgetPage(service, widget)
    qtbot.addWidget(page)

    page.pin_choice.buttons["top"].click()
    assert widget.pin_mode == "top"
    page.size_choice.buttons["compact"].click()
    assert widget.size_mode == "compact"
    assert page.preview.size_mode == "compact"
    page.opacity_slider.setValue(70)
    assert widget.opacity == pytest.approx(0.7)
    assert page.opacity_value.text() == "%70"

    # Widget menüsünden yapılan değişiklik sayfaya yansır
    widget.set_pin_mode("desktop")
    assert page.pin_choice.value() == "desktop"


def test_settings_persist_without_widget(qtbot, settings):
    page = WidgetPage(FakeService(), settings=settings)
    qtbot.addWidget(page)
    page.pin_choice.buttons["top"].click()
    page.size_choice.buttons["compact"].click()
    page.opacity_slider.setValue(90)
    assert page.desktop_widget is None

    saved = WidgetSettings.load(settings)
    assert (saved.pin_mode, saved.size_mode) == ("top", "compact")
    assert saved.opacity == pytest.approx(0.9)

    page2 = WidgetPage(FakeService(), settings=settings)
    qtbot.addWidget(page2)
    assert page2.pin_choice.value() == "top"
    assert page2.size_choice.value() == "compact"
    assert page2.opacity_slider.value() == 90


def test_reset_position(qtbot, settings):
    page = WidgetPage(FakeService(), settings=settings)
    qtbot.addWidget(page)
    page.set_widget_shown(True)
    widget = page.desktop_widget
    assert widget is not None
    widget.move(5, 5)
    page.reset_button.click()
    assert (widget.pos().x(), widget.pos().y()) != (5, 5)
    assert WidgetSettings.load(settings).position is None
    _close(page)
