"""Efekt matematiği ve EffectEngine testleri."""

from __future__ import annotations

import pytest

from justled.core import Color, Device, DeviceType, Zone
from justled.core.effects import (
    EFFECTS,
    BreathingEffect,
    ColorCycleEffect,
    EffectEngine,
    GradientEffect,
    RainbowEffect,
    RainbowWaveEffect,
    StaticEffect,
    StrobeEffect,
    WaveEffect,
    create_effect,
)

TIMES = [0.0, 0.37, 1.0, 2.5, 7.31]


def _close(a: list[Color], b: list[Color], tol: int = 1) -> bool:
    return len(a) == len(b) and all(
        abs(x.r - y.r) <= tol and abs(x.g - y.g) <= tol and abs(x.b - y.b) <= tol
        for x, y in zip(a, b, strict=True)
    )


def _device(native_id: str, *zone_sizes: int, connected: bool = True) -> Device:
    zones = [Zone(f"Z{i}", [Color.BLACK] * n) for i, n in enumerate(zone_sizes)]
    return Device(
        "mock", native_id, native_id, DeviceType.LEDSTRIP, zones=zones, connected=connected
    )


def test_registry_has_all_effects_with_turkish_names() -> None:
    expected = {
        "static",
        "breathing",
        "rainbow",
        "rainbow_wave",
        "color_cycle",
        "wave",
        "strobe",
        "gradient",
    }
    assert set(EFFECTS) == expected
    for key, cls in EFFECTS.items():
        assert cls.key == key
        assert cls.name
    assert EFFECTS["rainbow"].name == "Gökkuşağı"


@pytest.mark.parametrize("key", list(EFFECTS))
@pytest.mark.parametrize("count", [0, 1, 7, 60])
def test_render_length_and_types(key: str, count: int) -> None:
    effect = create_effect(key)
    for t in TIMES:
        frame = effect.render(t, count)
        assert len(frame) == count
        assert all(isinstance(c, Color) for c in frame)


@pytest.mark.parametrize("key", list(EFFECTS))
def test_render_is_deterministic(key: str) -> None:
    a, b = create_effect(key, speed=1.7), create_effect(key, speed=1.7)
    for t in TIMES:
        assert a.render(t, 24, 0.3, 0.5) == b.render(t, 24, 0.3, 0.5)


@pytest.mark.parametrize("key", list(EFFECTS))
def test_render_is_periodic(key: str) -> None:
    effect = create_effect(key, speed=1.3)
    period = effect.period()
    if period is None:
        assert effect.render(0.0, 16) == effect.render(123.4, 16)
        return
    for t in TIMES:
        assert _close(effect.render(t, 16), effect.render(t + period, 16))


@pytest.mark.parametrize("key", list(EFFECTS))
def test_brightness_scales_output(key: str) -> None:
    full = create_effect(key, brightness=1.0)
    half = create_effect(key, brightness=0.5)
    dark = create_effect(key, brightness=0.0)
    for t in TIMES:
        assert all(c == Color.BLACK for c in dark.render(t, 10))
        for f, h in zip(full.render(t, 10), half.render(t, 10), strict=True):
            assert abs(h.r - f.r * 0.5) <= 1
            assert abs(h.g - f.g * 0.5) <= 1
            assert abs(h.b - f.b * 0.5) <= 1


def test_params_are_clamped() -> None:
    effect = RainbowEffect(speed=99, brightness=3)
    assert effect.speed == 5.0
    assert effect.brightness == 1.0
    assert RainbowEffect(speed=0).speed == 0.1


def test_unknown_effect_key() -> None:
    with pytest.raises(KeyError):
        create_effect("nope")


def test_static_uses_first_color() -> None:
    red = Color(255, 0, 0)
    assert StaticEffect(colors=[red]).render(5.0, 3) == [red] * 3


def test_breathing_goes_dark_and_full() -> None:
    color = Color(0, 200, 255)
    effect = BreathingEffect(colors=[color])
    assert effect.render(0.0, 1) == [Color.BLACK]
    assert effect.render(effect.period() / 2, 1) == [color]


def test_rainbow_whole_device_same_color() -> None:
    frame = RainbowEffect().render(1.2, 12)
    assert len(set(frame)) == 1


def test_rainbow_wave_spreads_hues() -> None:
    frame = RainbowWaveEffect().render(0.0, 12)
    assert len(set(frame)) > 6


def test_color_cycle_hits_each_color() -> None:
    colors = [Color(255, 0, 0), Color(0, 255, 0), Color(0, 0, 255)]
    effect = ColorCycleEffect(colors=colors)
    step = effect.period() / len(colors)
    for i, color in enumerate(colors):
        assert effect.render(i * step, 1) == [color]


def test_wave_band_moves_and_depends_on_offset() -> None:
    effect = WaveEffect(colors=[Color(255, 0, 0)])
    a = effect.render(0.0, 30)
    b = effect.render(effect.period() / 3, 30)
    assert a != b
    assert effect.render(0.0, 30, offset=0.25) != a
    brightest = max(a, key=lambda c: c.r)
    dimmest = min(a, key=lambda c: c.r)
    assert brightest.r > 200
    assert dimmest.r < 40


def test_offset_shifts_wave_continuously() -> None:
    """Yan yana iki bölge tek bir uzun şerit gibi davranmalı."""
    effect = RainbowWaveEffect()
    whole = effect.render(0.8, 20, offset=0.0, span=1.0)
    left = effect.render(0.8, 10, offset=0.0, span=0.5)
    right = effect.render(0.8, 10, offset=0.5, span=0.5)
    assert _close(left + right, whole)


def test_strobe_flashes_then_rests() -> None:
    effect = StrobeEffect(colors=[Color.WHITE])
    assert effect.render(0.0, 1) == [Color.WHITE]
    assert effect.render(effect.period() * 0.9, 1) == [Color.BLACK]


def test_gradient_endpoints() -> None:
    a, b = Color(255, 0, 0), Color(0, 0, 255)
    frame = GradientEffect(colors=[a, b]).render(0.0, 50)
    assert frame[0].r > 240 and frame[0].b < 15
    assert frame[-1].b > 240 and frame[-1].r < 15


def test_engine_multi_zone_frames() -> None:
    devices = [_device("kb", 10, 4), _device("mouse", 2)]
    engine = EffectEngine(RainbowWaveEffect())
    frame = engine.frame(devices, 1.0)
    assert set(frame) == {("mock:kb", 0), ("mock:kb", 1), ("mock:mouse", 0)}
    assert len(frame[("mock:kb", 0)]) == 10
    assert len(frame[("mock:kb", 1)]) == 4
    assert len(frame[("mock:mouse", 0)]) == 2
    # Bölgeler farklı ofset alır: aynı ilk LED rengi olmamalı.
    assert frame[("mock:kb", 0)][0] != frame[("mock:mouse", 0)][0]


def test_engine_skips_empty_and_disconnected() -> None:
    devices = [
        _device("empty"),
        _device("zero_zone", 0, 3),
        _device("off", 5, connected=False),
    ]
    frame = EffectEngine(StaticEffect()).frame(devices, 0.0)
    assert set(frame) == {("mock:zero_zone", 1)}


def test_engine_targets_and_no_effect() -> None:
    devices = [_device("a", 3), _device("b", 3)]
    engine = EffectEngine(StaticEffect(), targets=["mock:b"])
    assert set(engine.frame(devices, 0.0)) == {("mock:b", 0)}
    engine.set_targets(None)
    assert len(engine.frame(devices, 0.0)) == 2
    engine.effect = None
    assert engine.frame(devices, 0.0) == {}
