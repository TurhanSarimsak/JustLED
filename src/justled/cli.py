"""JustLED komut satırı arayüzü (Qt'siz).

Kullanım: ``python -m justled.cli list`` veya ``python -m justled.cli set all #ff0000``.
"""

from __future__ import annotations

import argparse
import sys

from justled.core import Backend, BackendError, Color, DeviceManager


def build_parser() -> argparse.ArgumentParser:
    """Argüman ayrıştırıcısını kurar."""
    parser = argparse.ArgumentParser(
        prog="justled", description="JustLED: tüm RGB cihazlarını tek yerden yönet."
    )
    parser.add_argument("--host", default="127.0.0.1", help="OpenRGB SDK sunucu adresi")
    parser.add_argument("--port", type=int, default=6742, help="OpenRGB SDK portu")
    parser.add_argument("--mock", action="store_true", help="Sahte cihazlarla çalış")
    sub = parser.add_subparsers(dest="command", required=True)

    sub.add_parser("list", help="Cihazları listele")

    set_p = sub.add_parser("set", help="Cihaz rengini ayarla")
    set_p.add_argument("target", help="Cihaz kimliği (ör. openrgb:0) veya 'all'")
    set_p.add_argument("color", help="Hex renk (ör. #ff0000)")
    set_p.add_argument("--zone", type=int, default=None, help="Yalnızca bu bölge (0'dan)")
    return parser


def _make_backend(args: argparse.Namespace) -> Backend:
    if args.mock:
        from justled.backends.mock import MockBackend

        return MockBackend()
    from justled.backends.openrgb_backend import OpenRGBBackend

    return OpenRGBBackend(host=args.host, port=args.port)


def _print_devices(manager: DeviceManager) -> None:
    devices = manager.devices
    if not devices:
        print("Hiç cihaz bulunamadı.")
        return
    width = max(len(d.id) for d in devices)
    for d in devices:
        print(
            f"{d.id:<{width}}  {d.type.value:<13}  {d.led_count:>4} LED  "
            f"{d.primary_color.to_hex()}  {d.name}"
        )


def _run(args: argparse.Namespace, manager: DeviceManager) -> int:
    if args.command == "list":
        _print_devices(manager)
        return 0

    try:
        color = Color.from_hex(args.color)
    except ValueError:
        print(f"Geçersiz renk: {args.color} (ör. #ff0000)", file=sys.stderr)
        return 2

    if args.target == "all":
        if args.zone is not None:
            print("--zone, 'all' ile kullanılamaz.", file=sys.stderr)
            return 2
        manager.set_all(color)
        print(f"Tüm cihazlar {color.to_hex()} yapıldı.")
        return 0

    try:
        device = manager.get(args.target)
    except KeyError:
        print(f"Cihaz bulunamadı: {args.target}", file=sys.stderr)
        return 1
    manager.set_color(device.id, color, args.zone)
    zone_text = f" (bölge {args.zone})" if args.zone is not None else ""
    print(f"{device.name}{zone_text} {color.to_hex()} yapıldı.")
    return 0


def main(argv: list[str] | None = None) -> int:
    """CLI giriş noktası; çıkış kodunu döndürür."""
    # Windows konsolunda Türkçe karakterler bozulmasın.
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    args = build_parser().parse_args(argv)
    manager = DeviceManager()
    manager.add_backend(_make_backend(args))
    try:
        failures = manager.connect_all()
        if failures:
            for exc in failures.values():
                print(f"Hata: {exc}", file=sys.stderr)
            return 1
        manager.refresh()
        for name, exc in manager.last_errors.items():
            print(f"Uyarı ({name}): {exc}", file=sys.stderr)
        return _run(args, manager)
    except BackendError as exc:
        print(f"Hata: {exc}", file=sys.stderr)
        return 1
    finally:
        manager.disconnect_all()


if __name__ == "__main__":
    raise SystemExit(main())
