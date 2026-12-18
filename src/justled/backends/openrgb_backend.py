"""OpenRGB SDK sunucusu üzerinden cihaz kontrolü (openrgb-python)."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from contextlib import contextmanager, suppress
from typing import Any

from justled.core.backend import Backend, BackendError
from justled.core.color import Color
from justled.core.models import Device, DeviceType, Zone

ClientFactory = Callable[[str, int, str], Any]

# OpenRGB DeviceType (IntEnum) değerleri -> JustLED DeviceType.
# Sayısal değerlerle eşlenir; böylece kütüphane import edilmeden de test edilebilir.
_TYPE_MAP: dict[int, DeviceType] = {
    0: DeviceType.MOTHERBOARD,
    1: DeviceType.DRAM,
    2: DeviceType.GPU,
    3: DeviceType.COOLER,
    4: DeviceType.LEDSTRIP,
    5: DeviceType.KEYBOARD,
    6: DeviceType.MOUSE,
    7: DeviceType.MOUSEMAT,
    8: DeviceType.HEADSET,
    9: DeviceType.HEADSET_STAND,
    10: DeviceType.GAMEPAD,
    11: DeviceType.LIGHT,
    12: DeviceType.SPEAKER,
    18: DeviceType.KEYBOARD,  # KEYPAD
}


def map_device_type(value: Any) -> DeviceType:
    """OpenRGB cihaz türünü JustLED türüne çevirir; bilinmeyenler OTHER olur."""
    try:
        return _TYPE_MAP.get(int(value), DeviceType.OTHER)
    except (TypeError, ValueError):
        return DeviceType.OTHER


def _default_client_factory(host: str, port: int, name: str) -> Any:
    """Gerçek OpenRGBClient üretir (kurucu hemen bağlanır)."""
    from openrgb import OpenRGBClient

    return OpenRGBClient(address=host, port=port, name=name)


def _to_rgb(color: Color) -> Any:
    from openrgb.utils import RGBColor

    return RGBColor(color.r, color.g, color.b)


def _from_rgb(rgb: Any) -> Color:
    return Color(int(rgb.red), int(rgb.green), int(rgb.blue))


class OpenRGBBackend(Backend):
    """OpenRGB SDK Server'a bağlanan arka uç.

    native_id, cihazın ``client.devices`` içindeki sırasıdır (str). OpenRGB cihazları
    bu sırayla adresler; sıra yalnızca OpenRGB yeniden tarama yaptığında değişebilir.
    """

    name = "openrgb"

    def __init__(
        self,
        host: str = "127.0.0.1",
        port: int = 6742,
        client_name: str = "JustLED",
        client_factory: ClientFactory | None = None,
    ) -> None:
        self.host = host
        self.port = port
        self.client_name = client_name
        self._factory: ClientFactory = client_factory or _default_client_factory
        self._client: Any = None
        self._custom_mode_done: set[str] = set()

    # --- bağlantı -------------------------------------------------------------

    def _connection_message(self) -> str:
        return (
            f"OpenRGB'ye bağlanılamadı ({self.host}:{self.port}). "
            "OpenRGB açık ve SDK Server başlatılmış mı?"
        )

    def connect(self) -> None:
        """SDK sunucusuna bağlanır ve cihaz listesini alır."""
        if self._client is not None:
            return
        try:
            self._client = self._factory(self.host, self.port, self.client_name)
        except Exception as exc:  # soket, zaman aşımı, protokol hataları
            raise BackendError(f"{self._connection_message()} ({exc})") from exc
        self._custom_mode_done.clear()

    def disconnect(self) -> None:
        """Bağlantıyı kapatır; hatalar yutulur."""
        client, self._client = self._client, None
        self._custom_mode_done.clear()
        if client is not None:
            with suppress(Exception):  # kapanışta önemsiz
                client.disconnect()

    @property
    def connected(self) -> bool:
        return self._client is not None

    def _require_client(self) -> Any:
        if self._client is None:
            raise BackendError("OpenRGB arka ucu bağlı değil")
        return self._client

    @contextmanager
    def _wrap(self, action: str) -> Iterator[None]:
        """Kütüphane/soket hatalarını BackendError'a çevirir."""
        try:
            yield
        except BackendError:
            raise
        except (ConnectionError, TimeoutError) as exc:
            # Sunucu kapandı: bağlantıyı düşmüş say.
            self._client = None
            self._custom_mode_done.clear()
            raise BackendError(f"OpenRGB bağlantısı koptu ({action}): {exc}") from exc
        except Exception as exc:
            raise BackendError(f"OpenRGB hatası ({action}): {exc}") from exc

    def rescan(self) -> None:
        """Sunucudan güncel cihaz durumunu yeniden çeker (client.update)."""
        client = self._require_client()
        with self._wrap("cihazlar yenilenirken"):
            client.update()
        self._custom_mode_done.clear()

    # --- cihazlar -------------------------------------------------------------

    def _raw_device(self, native_id: str) -> Any:
        client = self._require_client()
        try:
            index = int(native_id)
            if index < 0:
                raise IndexError(index)
            return client.devices[index]
        except (ValueError, IndexError):
            raise BackendError(f"Cihaz bulunamadı: {native_id}") from None

    def _convert(self, index: int, raw: Any) -> Device:
        metadata = getattr(raw, "metadata", None)
        vendor = getattr(metadata, "vendor", None) or ""
        zones = [
            Zone(str(zone.name), [_from_rgb(c) for c in (zone.colors or [])]) for zone in raw.zones
        ]
        return Device(
            backend=self.name,
            native_id=str(index),
            name=str(raw.name),
            type=map_device_type(raw.type),
            vendor=str(vendor),
            zones=zones,
        )

    def list_devices(self) -> list[Device]:
        """Bilinen cihazları JustLED modeline çevirir (ağ isteği yapmaz)."""
        client = self._require_client()
        with self._wrap("cihazlar okunurken"):
            return [self._convert(i, raw) for i, raw in enumerate(client.devices)]

    def _ensure_custom_mode(self, native_id: str, raw: Any) -> None:
        """Cihazı bir kez doğrudan/özel moda alır (efekt modları renkleri ezmesin)."""
        if native_id in self._custom_mode_done:
            return
        set_custom = getattr(raw, "set_custom_mode", None)
        if set_custom is not None:
            with self._wrap("özel moda geçilirken"):
                set_custom()
        self._custom_mode_done.add(native_id)

    def set_zone_colors(self, native_id: str, zone_index: int, colors: list[Color]) -> None:
        """Bölgedeki her LED'e bir renk yazar; 0 LED'li bölgede işlem yapmaz."""
        raw = self._raw_device(native_id)
        if not 0 <= zone_index < len(raw.zones):
            raise BackendError(f"Geçersiz bölge: {zone_index}")
        zone = raw.zones[zone_index]
        led_count = len(zone.colors or [])
        if len(colors) != led_count:
            raise BackendError(f"{led_count} renk bekleniyordu, {len(colors)} geldi")
        if led_count == 0:
            return
        self._ensure_custom_mode(native_id, raw)
        with self._wrap("renk ayarlanırken"):
            # fast=False: kütüphane cihaz durumunu tazeler, list_devices güncel kalır.
            zone.set_colors([_to_rgb(c) for c in colors], fast=False)
