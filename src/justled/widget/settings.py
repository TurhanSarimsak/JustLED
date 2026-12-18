"""Masaüstü widget'ının kalıcı ayarları (QSettings, "widget" grubu)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

from PySide6.QtCore import QPoint, QSettings

PinMode = Literal["desktop", "top"]
SizeMode = Literal["wide", "compact"]

PIN_MODES: tuple[str, ...] = ("desktop", "top")
SIZE_MODES: tuple[str, ...] = ("wide", "compact")
OPACITY_MIN = 0.4
OPACITY_MAX = 1.0
GROUP = "widget"


def default_settings() -> QSettings:
    """Uygulamanın varsayılan ayar deposu."""
    return QSettings("JustLED", "JustLED")


def clamp_opacity(value: float) -> float:
    """Saydamlığı izin verilen aralığa sıkıştırır."""
    return round(max(OPACITY_MIN, min(OPACITY_MAX, float(value))), 2)


@dataclass(slots=True)
class WidgetSettings:
    """Widget ayarlarının bellek içi kopyası."""

    pin_mode: PinMode = "desktop"
    size_mode: SizeMode = "wide"
    opacity: float = 1.0
    position: QPoint | None = None
    visible: bool = False

    @classmethod
    def load(cls, store: QSettings) -> WidgetSettings:
        """Ayarları depodan okur; bozuk değerlerde varsayılana döner."""
        store.beginGroup(GROUP)
        try:
            pin = str(store.value("pin_mode", "desktop"))
            size = str(store.value("size_mode", "wide"))
            try:
                opacity = clamp_opacity(float(store.value("opacity", 1.0)))
            except (TypeError, ValueError):
                opacity = 1.0
            position: QPoint | None = None
            if store.contains("x") and store.contains("y"):
                try:
                    position = QPoint(int(store.value("x")), int(store.value("y")))
                except (TypeError, ValueError):
                    position = None
            visible = str(store.value("visible", "false")).lower() in ("true", "1")
        finally:
            store.endGroup()
        return cls(
            pin_mode=pin if pin in PIN_MODES else "desktop",  # type: ignore[arg-type]
            size_mode=size if size in SIZE_MODES else "wide",  # type: ignore[arg-type]
            opacity=opacity,
            position=position,
            visible=visible,
        )

    def save(self, store: QSettings) -> None:
        """Ayarları depoya yazar."""
        store.beginGroup(GROUP)
        try:
            store.setValue("pin_mode", self.pin_mode)
            store.setValue("size_mode", self.size_mode)
            store.setValue("opacity", self.opacity)
            store.setValue("visible", self.visible)
            if self.position is None:
                store.remove("x")
                store.remove("y")
            else:
                store.setValue("x", self.position.x())
                store.setValue("y", self.position.y())
        finally:
            store.endGroup()
        store.sync()
