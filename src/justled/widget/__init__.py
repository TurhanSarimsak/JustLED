"""Masaüstü widget'ı: pil seviyeleri ve LED durumları için yüzen panel."""

from __future__ import annotations

from justled.widget.desktop_widget import DesktopWidget, snap_to_edges, styled_menu
from justled.widget.panel import WidgetPanel
from justled.widget.settings import WidgetSettings, default_settings

__all__ = [
    "DesktopWidget",
    "WidgetPanel",
    "WidgetSettings",
    "default_settings",
    "snap_to_edges",
    "styled_menu",
]
