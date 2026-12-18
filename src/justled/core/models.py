"""Cihaz, bölge ve pil modelleri."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field
from enum import StrEnum

from justled.core.color import Color

LOW_BATTERY_THRESHOLD = 20


class DeviceType(StrEnum):
    """Cihaz türleri."""

    MOTHERBOARD = "motherboard"
    DRAM = "dram"
    GPU = "gpu"
    COOLER = "cooler"
    LEDSTRIP = "ledstrip"
    KEYBOARD = "keyboard"
    MOUSE = "mouse"
    MOUSEMAT = "mousemat"
    HEADSET = "headset"
    HEADSET_STAND = "headset_stand"
    GAMEPAD = "gamepad"
    SPEAKER = "speaker"
    LIGHT = "light"
    OTHER = "other"


class BatteryState(StrEnum):
    """Pil şarj durumu."""

    UNKNOWN = "unknown"
    DISCHARGING = "discharging"
    CHARGING = "charging"
    FULL = "full"


@dataclass(frozen=True, slots=True)
class Battery:
    """Pil bilgisi; seviye 0-100 veya bilinmiyorsa None."""

    level: int | None
    state: BatteryState = BatteryState.UNKNOWN

    def __post_init__(self) -> None:
        if self.level is not None and not 0 <= self.level <= 100:
            raise ValueError(f"Pil seviyesi 0-100 olmalı: {self.level!r}")

    @property
    def is_low(self) -> bool:
        """Şarj olmuyorsa ve seviye eşik altındaysa True."""
        return (
            self.level is not None
            and self.level <= LOW_BATTERY_THRESHOLD
            and self.state is not BatteryState.CHARGING
        )


@dataclass(slots=True)
class Zone:
    """Cihaz üzerindeki LED bölgesi."""

    name: str
    colors: list[Color] = field(default_factory=list)

    @property
    def led_count(self) -> int:
        return len(self.colors)


@dataclass(slots=True)
class Device:
    """Bir arka uç tarafından sunulan RGB cihazı."""

    backend: str
    native_id: str
    name: str
    type: DeviceType
    vendor: str = ""
    zones: list[Zone] = field(default_factory=list)
    battery: Battery | None = None
    wireless: bool = False
    connected: bool = True

    @property
    def id(self) -> str:
        """Uygulama genelinde benzersiz kimlik."""
        return f"{self.backend}:{self.native_id}"

    @property
    def led_count(self) -> int:
        return sum(zone.led_count for zone in self.zones)

    @property
    def colors(self) -> list[Color]:
        """Tüm bölgelerin LED renkleri tek listede."""
        return [color for zone in self.zones for color in zone.colors]

    @property
    def primary_color(self) -> Color:
        """En sık kullanılan renk; LED yoksa siyah."""
        colors = self.colors
        if not colors:
            return Color.BLACK
        return Counter(colors).most_common(1)[0][0]

    @property
    def is_off(self) -> bool:
        """Tüm LED'ler siyahsa True."""
        return all(color == Color.BLACK for color in self.colors)
