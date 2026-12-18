"""Arayüz bileşenleri vitrini; --screenshot PATH ile PNG kaydedip çıkar."""

from __future__ import annotations

import argparse
import dataclasses
import sys

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QApplication,
    QFrame,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMainWindow,
    QScrollArea,
    QVBoxLayout,
    QWidget,
)

from justled.backends.mock import MockBackend
from justled.core import Battery, BatteryState, Color, Device, DeviceType, Zone
from justled.ui.components import (
    BatteryIndicator,
    ColorPalette,
    DeviceGrid,
    HueSlider,
    LedStrip,
    ToggleSwitch,
)
from justled.ui.theme import apply_theme


def demo_devices() -> list[Device]:
    """MockBackend cihazları ve birkaç ek durum (şarj, kapalı, bağlantı yok)."""
    backend = MockBackend()
    backend.connect()
    devices = backend.list_devices()
    rainbow = [Color.from_hsv(i * 360 / 60, 1.0, 1.0) for i in range(60)]
    devices += [
        Device(
            "mock",
            "pad0",
            "Wireless Controller",
            DeviceType.GAMEPAD,
            "Sony",
            [Zone("Lightbar", [Color.from_hex("#ff2d95")] * 3)],
            Battery(42, BatteryState.CHARGING),
            wireless=True,
        ),
        Device(
            "mock",
            "strip0",
            "Kasa LED Şeridi",
            DeviceType.LEDSTRIP,
            "Generic",
            [Zone("Şerit", rainbow)],
        ),
        Device(
            "mock",
            "fan0",
            "Galahad II Trinity",
            DeviceType.COOLER,
            "Lian Li",
            [Zone("Fan", [Color.BLACK] * 12)],
        ),
        Device(
            "mock",
            "spk0",
            "Nommo V2",
            DeviceType.SPEAKER,
            "Razer",
            [Zone("Alt", [Color.from_hex("#00e5ff")] * 4)],
            Battery(None),
            wireless=True,
            connected=False,
        ),
    ]
    return devices


def section(title: str, body: QWidget) -> QFrame:
    """Başlıklı kart bölümü."""
    card = QFrame()
    card.setObjectName("Card")
    layout = QVBoxLayout(card)
    layout.setContentsMargins(20, 16, 20, 18)
    layout.setSpacing(12)
    label = QLabel(title)
    label.setStyleSheet("font-weight: 600; font-size: 11pt; background: transparent;")
    layout.addWidget(label)
    layout.addWidget(body)
    layout.addStretch(1)
    return card


def transparent() -> QWidget:
    widget = QWidget()
    widget.setStyleSheet("background: transparent;")
    return widget


def build_window() -> QMainWindow:
    window = QMainWindow()
    window.setWindowTitle("JustLED — Bileşen Vitrini")
    root = QWidget()
    outer = QVBoxLayout(root)
    outer.setContentsMargins(28, 24, 28, 24)
    outer.setSpacing(18)

    title = QLabel("Bileşen Vitrini")
    title.setObjectName("PageTitle")
    subtitle = QLabel("Sahte arka uçtan gelen cihazlarla JustLED arayüz bileşenleri")
    subtitle.setObjectName("PageSubtitle")
    outer.addWidget(title)
    outer.addWidget(subtitle)

    devices = demo_devices()
    grid = DeviceGrid()
    grid.set_devices(devices)
    grid.set_selected(devices[4].id)
    scroll = QScrollArea()
    scroll.setWidgetResizable(True)
    scroll.setFrameShape(QFrame.Shape.NoFrame)
    scroll.setWidget(grid)
    scroll.setStyleSheet(
        "QScrollArea, QScrollArea > QWidget > QWidget { background: transparent; }"
    )
    scroll.setMinimumHeight(540)
    outer.addWidget(scroll, 1)

    row = QHBoxLayout()
    row.setSpacing(18)

    # Pil göstergeleri
    batteries = transparent()
    bl = QHBoxLayout(batteries)
    bl.setContentsMargins(0, 0, 0, 0)
    bl.setSpacing(16)
    for battery in (
        Battery(76, BatteryState.DISCHARGING),
        Battery(42, BatteryState.CHARGING),
        Battery(18, BatteryState.DISCHARGING),
        Battery(None),
    ):
        bl.addWidget(BatteryIndicator(battery, "large"))
    bl.addStretch(1)
    row.addWidget(section("Pil göstergeleri", batteries), 3)

    # Renk seçimi
    colors = transparent()
    cl = QVBoxLayout(colors)
    cl.setContentsMargins(0, 0, 0, 0)
    cl.setSpacing(12)
    palette = ColorPalette()
    hue = HueSlider(265)
    preview = LedStrip([hue.color] * 8)
    palette.colorChosen.connect(lambda c: preview.set_colors([c] * 8))
    hue.colorChanged.connect(lambda c: preview.set_colors([c] * 8))
    palette.select(Color.from_hex("#7c5cff"))
    cl.addWidget(palette)
    cl.addWidget(hue)
    cl.addWidget(preview)
    row.addWidget(section("Renk seçimi", colors), 3)

    # Anahtarlar ve LED önizlemeleri
    misc = transparent()
    ml = QGridLayout(misc)
    ml.setContentsMargins(0, 0, 0, 0)
    ml.setHorizontalSpacing(12)
    ml.setVerticalSpacing(10)
    for i, (text, on) in enumerate((("Senkronizasyon", True), ("Uyku modunda kapat", False))):
        label = QLabel(text)
        label.setStyleSheet("background: transparent;")
        ml.addWidget(label, i, 0)
        ml.addWidget(ToggleSwitch(on), i, 1, Qt.AlignmentFlag.AlignRight)
    rainbow = [Color.from_hsv(i * 30, 1.0, 1.0) for i in range(12)]
    ml.addWidget(LedStrip(rainbow), 2, 0, 1, 2)
    ml.addWidget(LedStrip([Color.from_hsv(i * 3, 0.9, 1.0) for i in range(120)]), 3, 0, 1, 2)
    ml.addWidget(LedStrip(rainbow, off=True), 4, 0, 1, 2)
    row.addWidget(section("Anahtarlar ve LED önizleme", misc), 3)

    outer.addLayout(row)
    window.setCentralWidget(root)
    window.resize(1320, 980)
    # Örnek: kart güncellemesi (yeniden kullanım)
    updated = [dataclasses.replace(d) for d in devices]
    QTimer.singleShot(300, lambda: grid.set_devices(updated))
    return window


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--screenshot", metavar="PATH", help="PNG kaydet ve çık")
    args = parser.parse_args()

    app = QApplication(sys.argv)
    apply_theme(app)
    window = build_window()
    window.show()
    if args.screenshot:

        def grab() -> None:
            # Üzerine gelme görünümünü göstermek için bir kartı vurgula
            grid = window.findChild(DeviceGrid)
            card = grid.card("mock:mouse0") if grid else None
            if card is not None:
                card.setProperty("hoverProgress", 1.0)
            QApplication.processEvents()
            window.grab().save(args.screenshot)
            app.quit()

        QTimer.singleShot(1200, grab)
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
