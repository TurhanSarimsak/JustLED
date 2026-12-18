"""Arka uçları bir araya getiren cihaz yöneticisi."""

from __future__ import annotations

import contextlib

from justled.core.backend import Backend
from justled.core.color import Color
from justled.core.models import Device


class DeviceManager:
    """Birden çok arka ucu tek noktadan yönetir (Qt'siz, senkron)."""

    def __init__(self) -> None:
        self._backends: dict[str, Backend] = {}
        self._devices: list[Device] = []
        self.last_errors: dict[str, Exception] = {}

    def add_backend(self, backend: Backend) -> None:
        if backend.name in self._backends:
            raise ValueError(f"Arka uç zaten ekli: {backend.name}")
        self._backends[backend.name] = backend

    @property
    def backends(self) -> list[Backend]:
        return list(self._backends.values())

    def connect_all(self) -> dict[str, Exception]:
        """Tüm arka uçlara bağlanır; hataları ada göre döndürür, fırlatmaz."""
        failures: dict[str, Exception] = {}
        for name, backend in self._backends.items():
            try:
                backend.connect()
            except Exception as exc:  # her hata raporlanır
                failures[name] = exc
        return failures

    def disconnect_all(self) -> None:
        for backend in self._backends.values():
            # Kapanışta hatalar yutulur.
            with contextlib.suppress(Exception):
                backend.disconnect()
        self._devices = []

    def refresh(self) -> list[Device]:
        """Bağlı arka uçlardan cihazları toplar ve önbelleğe alır."""
        devices: list[Device] = []
        errors: dict[str, Exception] = {}
        for name, backend in self._backends.items():
            if not backend.connected:
                continue
            try:
                devices.extend(backend.list_devices())
            except Exception as exc:  # hatalı arka uç atlanır
                errors[name] = exc
        self._devices = devices
        self.last_errors = errors
        return list(devices)

    @property
    def devices(self) -> list[Device]:
        return list(self._devices)

    def get(self, device_id: str) -> Device:
        for device in self._devices:
            if device.id == device_id:
                return device
        raise KeyError(device_id)

    def wireless_devices(self) -> list[Device]:
        """Pil bilgisi olan veya kablosuz cihazlar."""
        return [d for d in self._devices if d.wireless or d.battery is not None]

    def _route(self, device_id: str) -> tuple[Backend, str]:
        backend_name, sep, native_id = device_id.partition(":")
        if not sep or backend_name not in self._backends:
            raise KeyError(device_id)
        return self._backends[backend_name], native_id

    def set_color(self, device_id: str, color: Color, zone_index: int | None = None) -> None:
        backend, native_id = self._route(device_id)
        backend.set_color(native_id, color, zone_index)

    def set_all(self, color: Color) -> None:
        """Bağlı tüm arka uçlardaki tüm cihazları tek renge boyar."""
        for backend in self._backends.values():
            if not backend.connected:
                continue
            for device in backend.list_devices():
                backend.set_color(device.native_id, color)
