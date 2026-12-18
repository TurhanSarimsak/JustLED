"""JustLED uygulama simgesini (packaging/justled.ico) üretir.

Kullanım (depo kökünden):
    .venv\\Scripts\\python.exe packaging\\make_icon.py

PySide6 ile her boyut için ayrı PNG çizer ve bunları PNG sıkıştırmalı çok boyutlu bir
.ico dosyasında birleştirir (Windows Vista+ PNG girişli ICO'yu destekler).
"""

from __future__ import annotations

import struct
import sys
from pathlib import Path

from PySide6.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRectF, Qt
from PySide6.QtGui import (
    QColor,
    QConicalGradient,
    QGuiApplication,
    QImage,
    QPainter,
    QPainterPath,
    QPen,
    QRadialGradient,
)

SIZES = (16, 24, 32, 48, 64, 128, 256)
OUT = Path(__file__).resolve().parent / "justled.ico"


def render(size: int) -> bytes:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = float(size)

    # Koyu yuvarlatılmış kare zemin
    bg = QPainterPath()
    bg.addRoundedRect(QRectF(0, 0, s, s), s * 0.22, s * 0.22)
    p.fillPath(bg, QColor("#12131a"))

    # RGB halka (konik gradyan)
    center = QPointF(s / 2, s / 2)
    ring = QConicalGradient(center, 90)
    for pos, col in (
        (0.0, "#ff3b6b"),
        (0.17, "#ffb02e"),
        (0.33, "#f8ff3a"),
        (0.5, "#2eff8c"),
        (0.67, "#2ec8ff"),
        (0.83, "#8a5cff"),
        (1.0, "#ff3b6b"),
    ):
        ring.setColorAt(pos, QColor(col))
    pen = QPen(ring, max(1.5, s * 0.11))
    pen.setCapStyle(Qt.PenCapStyle.RoundCap)
    p.setPen(pen)
    r = s * 0.31
    p.drawEllipse(center, r, r)

    # Ortada parlayan LED
    glow = QRadialGradient(center, s * 0.2)
    glow.setColorAt(0.0, QColor(255, 255, 255, 255))
    glow.setColorAt(0.45, QColor(120, 220, 255, 230))
    glow.setColorAt(1.0, QColor(120, 220, 255, 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(glow)
    p.drawEllipse(center, s * 0.2, s * 0.2)
    p.end()

    data = QByteArray()
    buf = QBuffer(data)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    img.save(buf, "PNG")
    buf.close()
    return bytes(data.data())


def build_ico(images: list[tuple[int, bytes]]) -> bytes:
    header = struct.pack("<HHH", 0, 1, len(images))
    offset = 6 + 16 * len(images)
    entries = b""
    blobs = b""
    for size, png in images:
        dim = 0 if size >= 256 else size
        entries += struct.pack("<BBBBHHII", dim, dim, 0, 0, 1, 32, len(png), offset)
        blobs += png
        offset += len(png)
    return header + entries + blobs


def main() -> int:
    _app = QGuiApplication.instance() or QGuiApplication(sys.argv[:1])
    OUT.write_bytes(build_ico([(sz, render(sz)) for sz in SIZES]))
    print(f"Simge yazıldı: {OUT}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
