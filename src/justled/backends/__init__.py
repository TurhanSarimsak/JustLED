"""Donanım arka uçları."""

from __future__ import annotations

from justled.backends.mock import MockBackend
from justled.backends.openrgb_backend import OpenRGBBackend
from justled.backends.windows_battery import WindowsBatteryBackend

__all__ = ["MockBackend", "OpenRGBBackend", "WindowsBatteryBackend"]
