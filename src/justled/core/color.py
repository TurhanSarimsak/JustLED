"""RGB renk modeli."""

from __future__ import annotations

import colorsys
from dataclasses import dataclass
from typing import ClassVar


def _clamp(value: float) -> int:
    """Değeri 0-255 aralığına yuvarlayıp sıkıştırır."""
    return max(0, min(255, round(value)))


@dataclass(frozen=True, slots=True)
class Color:
    """Değiştirilemez 8-bit RGB renk."""

    r: int
    g: int
    b: int

    BLACK: ClassVar[Color]
    WHITE: ClassVar[Color]

    def __post_init__(self) -> None:
        for name in ("r", "g", "b"):
            value = getattr(self, name)
            if not isinstance(value, int) or isinstance(value, bool) or not 0 <= value <= 255:
                raise ValueError(f"{name} 0-255 arası tamsayı olmalı: {value!r}")

    @classmethod
    def from_hex(cls, text: str) -> Color:
        """'#RRGGBB' veya 'RRGGBB' metninden renk üretir."""
        raw = text.strip().removeprefix("#")
        if len(raw) != 6:
            raise ValueError(f"Geçersiz hex renk: {text!r}")
        try:
            value = int(raw, 16)
        except ValueError as exc:
            raise ValueError(f"Geçersiz hex renk: {text!r}") from exc
        return cls((value >> 16) & 0xFF, (value >> 8) & 0xFF, value & 0xFF)

    @classmethod
    def from_hsv(cls, h: float, s: float, v: float) -> Color:
        """HSV'den renk üretir (h: 0-360, s/v: 0-1)."""
        if not 0 <= s <= 1 or not 0 <= v <= 1:
            raise ValueError("s ve v 0-1 aralığında olmalı")
        r, g, b = colorsys.hsv_to_rgb((h % 360) / 360, s, v)
        return cls(_clamp(r * 255), _clamp(g * 255), _clamp(b * 255))

    def to_hex(self) -> str:
        """'#rrggbb' biçiminde döndürür."""
        return f"#{self.r:02x}{self.g:02x}{self.b:02x}"

    def to_tuple(self) -> tuple[int, int, int]:
        return (self.r, self.g, self.b)

    def scaled(self, factor: float) -> Color:
        """Parlaklığı ölçekler; faktör 0-1 aralığına sıkıştırılır."""
        f = max(0.0, min(1.0, factor))
        return Color(_clamp(self.r * f), _clamp(self.g * f), _clamp(self.b * f))

    def lerp(self, other: Color, t: float) -> Color:
        """İki renk arasında doğrusal geçiş (t: 0-1)."""
        t = max(0.0, min(1.0, t))
        return Color(
            _clamp(self.r + (other.r - self.r) * t),
            _clamp(self.g + (other.g - self.g) * t),
            _clamp(self.b + (other.b - self.b) * t),
        )


Color.BLACK = Color(0, 0, 0)
Color.WHITE = Color(255, 255, 255)
