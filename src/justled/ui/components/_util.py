"""Bileşenler için ortak renk ve yazı tipi yardımcıları."""

from __future__ import annotations

from functools import cache

from PySide6.QtGui import QColor, QFontDatabase

from justled.core import Color
from justled.ui.theme import COLORS


def qcolor(value: Color | str, alpha: int = 255) -> QColor:
    """Color veya hex metnini QColor'a çevirir."""
    result = QColor(value.r, value.g, value.b) if isinstance(value, Color) else QColor(value)
    result.setAlpha(alpha)
    return result


def theme(key: str, alpha: int = 255) -> QColor:
    """Tema paletinden QColor döndürür."""
    return qcolor(COLORS[key], alpha)


def mix(a: QColor, b: QColor, t: float) -> QColor:
    """İki QColor arasında doğrusal karışım (t: 0-1)."""
    t = max(0.0, min(1.0, t))
    return QColor(
        round(a.red() + (b.red() - a.red()) * t),
        round(a.green() + (b.green() - a.green()) * t),
        round(a.blue() + (b.blue() - a.blue()) * t),
        round(a.alpha() + (b.alpha() - a.alpha()) * t),
    )


def brightness(color: Color) -> float:
    """Rengin algılanan parlaklığı (0-1)."""
    return (0.2126 * color.r + 0.7152 * color.g + 0.0722 * color.b) / 255


def vividness(color: Color) -> float:
    """Parıltı için renk canlılığı: en parlak kanal (0-1)."""
    return max(color.r, color.g, color.b) / 255


@cache
def icon_font_family() -> str | None:
    """Kullanılabilir Windows simge yazı tipini döndürür (yoksa None)."""
    families = set(QFontDatabase.families())
    for name in ("Segoe Fluent Icons", "Segoe MDL2 Assets"):
        if name in families:
            return name
    return None
