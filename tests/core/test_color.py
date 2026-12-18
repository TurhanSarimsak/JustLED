from __future__ import annotations

import pytest

from justled.core import Color


def test_hex_roundtrip() -> None:
    assert Color.from_hex("#FF8000").to_hex() == "#ff8000"
    assert Color.from_hex("00ff7f") == Color(0, 255, 127)
    assert Color(1, 2, 3).to_tuple() == (1, 2, 3)


@pytest.mark.parametrize("text", ["#fff", "zzzzzz", "#1234567", ""])
def test_hex_invalid(text: str) -> None:
    with pytest.raises(ValueError):
        Color.from_hex(text)


@pytest.mark.parametrize("args", [(-1, 0, 0), (0, 256, 0), (0, 0, 1.5)])
def test_validation(args: tuple[int, int, int]) -> None:
    with pytest.raises(ValueError):
        Color(*args)


def test_constants() -> None:
    assert Color(0, 0, 0) == Color.BLACK
    assert Color(255, 255, 255) == Color.WHITE


def test_from_hsv() -> None:
    assert Color.from_hsv(0, 1, 1) == Color(255, 0, 0)
    assert Color.from_hsv(120, 1, 1) == Color(0, 255, 0)
    assert Color.from_hsv(360 + 240, 1, 1) == Color(0, 0, 255)
    assert Color.from_hsv(0, 0, 0) == Color.BLACK


def test_scaled_clamps() -> None:
    c = Color(200, 100, 50)
    assert c.scaled(0.5) == Color(100, 50, 25)
    assert c.scaled(2.0) == c
    assert c.scaled(-1) == Color.BLACK


def test_lerp() -> None:
    assert Color.BLACK.lerp(Color.WHITE, 0.5) == Color(128, 128, 128)
    assert Color.BLACK.lerp(Color.WHITE, 0) == Color.BLACK
    assert Color.BLACK.lerp(Color.WHITE, 1) == Color.WHITE
