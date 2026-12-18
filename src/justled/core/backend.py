"""Donanım arka uçları için soyut arayüz."""

from __future__ import annotations

from abc import ABC, abstractmethod

from justled.core.color import Color
from justled.core.models import Battery, Device


class BackendError(Exception):
    """Arka uç işlemi başarısız olduğunda fırlatılır."""


class Backend(ABC):
    """Tüm RGB arka uçlarının temel sınıfı."""

    name: str
    supports_battery: bool = False

    @abstractmethod
    def connect(self) -> None:
        """Arka uca bağlanır."""

    @abstractmethod
    def disconnect(self) -> None:
        """Bağlantıyı kapatır."""

    @property
    @abstractmethod
    def connected(self) -> bool:
        """Bağlı mı?"""

    @abstractmethod
    def list_devices(self) -> list[Device]:
        """Arka ucun gördüğü cihazları döndürür."""

    @abstractmethod
    def set_zone_colors(self, native_id: str, zone_index: int, colors: list[Color]) -> None:
        """Bir bölgenin LED renklerini ayarlar."""

    def set_color(self, native_id: str, color: Color, zone_index: int | None = None) -> None:
        """Bölgenin (verilmezse tüm bölgelerin) tüm LED'lerini tek renge boyar."""
        device = next((d for d in self.list_devices() if d.native_id == native_id), None)
        if device is None:
            raise BackendError(f"Cihaz bulunamadı: {native_id}")
        if zone_index is None:
            indices = range(len(device.zones))
        elif 0 <= zone_index < len(device.zones):
            indices = range(zone_index, zone_index + 1)
        else:
            raise BackendError(f"Geçersiz bölge: {zone_index}")
        for index in indices:
            self.set_zone_colors(native_id, index, [color] * device.zones[index].led_count)

    def read_battery(self, native_id: str) -> Battery | None:
        """Pil bilgisini okur; desteklenmiyorsa None."""
        return None
