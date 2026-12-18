"""Efekt motoru: Qt'den bağımsız, saf ve deterministik LED animasyonları."""

from __future__ import annotations

import math
from abc import ABC, abstractmethod
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import ClassVar

from justled.core.color import Color
from justled.core.models import Device

SPEED_MIN = 0.1
SPEED_MAX = 5.0

FrameKey = tuple[str, int]
Frame = dict[FrameKey, list[Color]]


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def _frac(value: float) -> float:
    """Sayının kesirli kısmı (negatifler için de 0-1)."""
    return value - math.floor(value)


def _smoothstep(value: float) -> float:
    """Yumuşak geçiş eğrisi (0-1 → 0-1)."""
    x = _clamp01(value)
    return x * x * (3.0 - 2.0 * x)


def _positions(led_count: int, offset: float, span: float) -> list[float]:
    """Her LED'in tüm PC şeridi üzerindeki konumu (LED merkezleri)."""
    return [offset + span * (i + 0.5) / led_count for i in range(led_count)]


def _sample(colors: Sequence[Color], position: float) -> Color:
    """Renk listesini 0-1 aralığında degrade olarak örnekler."""
    if len(colors) == 1:
        return colors[0]
    scaled = _clamp01(position) * (len(colors) - 1)
    index = min(int(scaled), len(colors) - 2)
    return colors[index].lerp(colors[index + 1], scaled - index)


def _palette(*hexes: str) -> list[Color]:
    return [Color.from_hex(h) for h in hexes]


@dataclass
class Effect(ABC):
    """Tüm efektlerin temel sınıfı; render() her LED için bir renk döndürür."""

    name: ClassVar[str] = ""
    key: ClassVar[str] = ""
    description: ClassVar[str] = ""
    uses_colors: ClassVar[bool] = False
    min_colors: ClassVar[int] = 0
    max_colors: ClassVar[int] = 0

    speed: float = 1.0
    brightness: float = 1.0
    colors: list[Color] = field(default_factory=list)

    def __post_init__(self) -> None:
        self.speed = max(SPEED_MIN, min(SPEED_MAX, float(self.speed)))
        self.brightness = _clamp01(float(self.brightness))
        self.colors = list(self.colors)
        if self.uses_colors and not self.colors:
            self.colors = [Color.WHITE] * max(self.min_colors, 1)

    def render(
        self, t: float, led_count: int, offset: float = 0.0, span: float = 1.0
    ) -> list[Color]:
        """t anındaki LED renkleri; offset/span cihazın PC genelindeki konumudur."""
        if led_count <= 0:
            return []
        dim = self.brightness
        return [c.scaled(dim) for c in self._render(t, led_count, offset, span)]

    def period(self) -> float | None:
        """Animasyon periyodu (saniye); sabit efektlerde None."""
        return None

    @abstractmethod
    def _render(self, t: float, led_count: int, offset: float, span: float) -> list[Color]:
        """Parlaklık uygulanmamış ham kare."""


@dataclass
class StaticEffect(Effect):
    """Tek renk, sabit."""

    name: ClassVar[str] = "Sabit"
    key: ClassVar[str] = "static"
    description: ClassVar[str] = "Tek renk, hareketsiz"
    uses_colors: ClassVar[bool] = True
    min_colors: ClassVar[int] = 1
    max_colors: ClassVar[int] = 1

    colors: list[Color] = field(default_factory=lambda: _palette("#7c5cff"))

    def _render(self, t: float, led_count: int, offset: float, span: float) -> list[Color]:
        return [self.colors[0]] * led_count


@dataclass
class BreathingEffect(Effect):
    """Renk ile karanlık arasında yumuşak nefes alma."""

    name: ClassVar[str] = "Nefes"
    key: ClassVar[str] = "breathing"
    description: ClassVar[str] = "Yavaşça parlayıp söner"
    uses_colors: ClassVar[bool] = True
    min_colors: ClassVar[int] = 1
    max_colors: ClassVar[int] = 1

    colors: list[Color] = field(default_factory=lambda: _palette("#00e5ff"))

    def period(self) -> float:
        return 4.0 / self.speed

    def _render(self, t: float, led_count: int, offset: float, span: float) -> list[Color]:
        wave = 0.5 - 0.5 * math.cos(2 * math.pi * t / self.period())
        level = _smoothstep(wave)
        return [Color.BLACK.lerp(self.colors[0], level)] * led_count


@dataclass
class RainbowEffect(Effect):
    """Tüm cihaz aynı anda gökkuşağı tonlarında döner."""

    name: ClassVar[str] = "Gökkuşağı"
    key: ClassVar[str] = "rainbow"
    description: ClassVar[str] = "Tüm tonlarda döngü"

    def period(self) -> float:
        return 10.0 / self.speed

    def _render(self, t: float, led_count: int, offset: float, span: float) -> list[Color]:
        hue = 360.0 * _frac(t / self.period())
        return [Color.from_hsv(hue, 1.0, 1.0)] * led_count


@dataclass
class RainbowWaveEffect(Effect):
    """Tonlar LED'lere ve cihazlara yayılarak akar."""

    name: ClassVar[str] = "Gökkuşağı dalgası"
    key: ClassVar[str] = "rainbow_wave"
    description: ClassVar[str] = "Cihazlara yayılan renkler"

    def period(self) -> float:
        return 5.0 / self.speed

    def _render(self, t: float, led_count: int, offset: float, span: float) -> list[Color]:
        shift = t / self.period()
        return [
            Color.from_hsv(360.0 * _frac(p - shift), 1.0, 1.0)
            for p in _positions(led_count, offset, span)
        ]


@dataclass
class ColorCycleEffect(Effect):
    """Kullanıcı renk listesi arasında yumuşak geçiş."""

    name: ClassVar[str] = "Renk döngüsü"
    key: ClassVar[str] = "color_cycle"
    description: ClassVar[str] = "Renkler arasında geçiş"
    uses_colors: ClassVar[bool] = True
    min_colors: ClassVar[int] = 2
    max_colors: ClassVar[int] = 6

    colors: list[Color] = field(
        default_factory=lambda: _palette("#ff1744", "#7c5cff", "#00e5ff", "#00e676")
    )

    def period(self) -> float:
        return 3.0 * len(self.colors) / self.speed

    def _render(self, t: float, led_count: int, offset: float, span: float) -> list[Color]:
        count = len(self.colors)
        phase = _frac(t / self.period()) * count
        index = int(phase) % count
        mixed = self.colors[index].lerp(
            self.colors[(index + 1) % count], _smoothstep(phase - int(phase))
        )
        return [mixed] * led_count


@dataclass
class WaveEffect(Effect):
    """Loş bir zemin üzerinde kayan parlak renk bandı."""

    name: ClassVar[str] = "Dalga"
    key: ClassVar[str] = "wave"
    description: ClassVar[str] = "Kayan parlak bir şerit"
    uses_colors: ClassVar[bool] = True
    min_colors: ClassVar[int] = 1
    max_colors: ClassVar[int] = 2

    colors: list[Color] = field(default_factory=lambda: _palette("#ff4fd8"))
    width: float = 0.14
    base_level: float = 0.08

    def period(self) -> float:
        return 2.5 / self.speed

    def _render(self, t: float, led_count: int, offset: float, span: float) -> list[Color]:
        band = self.colors[0]
        base = self.colors[1] if len(self.colors) > 1 else band.scaled(self.base_level)
        center = _frac(t / self.period())
        result = []
        for p in _positions(led_count, offset, span):
            distance = abs(_frac(p - center + 0.5) - 0.5)  # dairesel uzaklık
            intensity = math.exp(-((distance / self.width) ** 2))
            result.append(base.lerp(band, intensity))
        return result


@dataclass
class StrobeEffect(Effect):
    """Yumuşak sönümlü flaş darbeleri."""

    name: ClassVar[str] = "Flaş"
    key: ClassVar[str] = "strobe"
    description: ClassVar[str] = "Ritmik, yumuşak flaşlar"
    uses_colors: ClassVar[bool] = True
    min_colors: ClassVar[int] = 1
    max_colors: ClassVar[int] = 1

    colors: list[Color] = field(default_factory=lambda: _palette("#ffffff"))
    decay: float = 0.45

    def period(self) -> float:
        return 1.2 / self.speed

    def _render(self, t: float, led_count: int, offset: float, span: float) -> list[Color]:
        phase = _frac(t / self.period())
        level = (1.0 - phase / self.decay) ** 2 if phase < self.decay else 0.0
        return [Color.BLACK.lerp(self.colors[0], level)] * led_count


@dataclass
class GradientEffect(Effect):
    """İki veya daha fazla renkten sabit degrade."""

    name: ClassVar[str] = "Gradyan"
    key: ClassVar[str] = "gradient"
    description: ClassVar[str] = "Renkler arası sabit geçiş"
    uses_colors: ClassVar[bool] = True
    min_colors: ClassVar[int] = 2
    max_colors: ClassVar[int] = 5

    colors: list[Color] = field(default_factory=lambda: _palette("#2979ff", "#ff4fd8"))

    def _render(self, t: float, led_count: int, offset: float, span: float) -> list[Color]:
        return [_sample(self.colors, p) for p in _positions(led_count, offset, span)]


EFFECTS: dict[str, type[Effect]] = {
    cls.key: cls
    for cls in (
        StaticEffect,
        BreathingEffect,
        RainbowEffect,
        RainbowWaveEffect,
        ColorCycleEffect,
        WaveEffect,
        StrobeEffect,
        GradientEffect,
    )
}


def create_effect(key: str, **params: object) -> Effect:
    """Kayıt defterinden efekt örneği üretir."""
    try:
        cls = EFFECTS[key]
    except KeyError as exc:
        raise KeyError(f"Bilinmeyen efekt: {key!r}") from exc
    return cls(**params)  # type: ignore[arg-type]


class EffectEngine:
    """Etkin efekti hedef cihazlara uygulayıp bölge başına kare üretir."""

    def __init__(self, effect: Effect | None = None, targets: Iterable[str] | None = None) -> None:
        self.effect: Effect | None = effect
        self.targets: set[str] | None = set(targets) if targets is not None else None

    def set_targets(self, targets: Iterable[str] | None) -> None:
        """Hedef cihaz kimlikleri; None tüm cihazlar demektir."""
        self.targets = set(targets) if targets is not None else None

    def _selected(self, devices: Iterable[Device]) -> list[Device]:
        return [
            d
            for d in devices
            if d.connected and d.led_count > 0 and (self.targets is None or d.id in self.targets)
        ]

    def frame(self, devices: Sequence[Device], t: float) -> Frame:
        """t anı için (cihaz_id, bölge) → renkler eşlemesi.

        Her LED'li bölge tüm PC şeridinin eşit bir dilimini alır; böylece dalgalar
        cihazdan cihaza akar.
        """
        if self.effect is None:
            return {}
        zones = [
            (device.id, index, zone.led_count)
            for device in self._selected(devices)
            for index, zone in enumerate(device.zones)
            if zone.led_count > 0
        ]
        if not zones:
            return {}
        span = 1.0 / len(zones)
        return {
            (device_id, index): self.effect.render(t, count, offset=n * span, span=span)
            for n, (device_id, index, count) in enumerate(zones)
        }
