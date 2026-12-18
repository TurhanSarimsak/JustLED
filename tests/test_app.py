import justled
from justled.ui.main_window import PAGES, MainWindow


def test_version():
    assert justled.__version__


def test_main_window_navigation(qtbot):
    window = MainWindow()
    qtbot.addWidget(window)

    assert window.pages.count() == len(PAGES)
    assert window.pages.currentIndex() == 0

    window.nav_group.button(2).click()
    assert window.pages.currentIndex() == 2
