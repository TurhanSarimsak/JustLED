"""Arayüz ile DeviceManager arasındaki iş parçacıklı köprü.

Tüm ağ/donanım G/Ç'si bir işçi iş parçacığında yapılır; arayüz hiçbir zaman
bloklanmaz. Renk komutları kuyruğa alınır ve aynı hedefe giden bekleyen
komutlar birleştirilir (en son gelen kazanır).
"""

from __future__ import annotations

import dataclasses
import logging
import threading
import time
from collections.abc import Callable

from PySide6.QtCore import QObject, QThread, QTimer, Signal, Slot

from justled.core import Color, Device, DeviceManager, Zone

log = logging.getLogger(__name__)

EMIT_INTERVAL_MS = 100  # devicesChanged en fazla ~10/sn
RECONNECT_INTERVAL_S = 15.0  # bağlanamayan arka uçları yoklamada yeniden dene
STOP_TIMEOUT_MS = 5000

FrameKey = tuple[str, int]
OpKey = tuple[object, ...]


class _Worker(QObject):
    """İşçi iş parçacığında bekleyen komutları yürütür."""

    snapshotReady = Signal(object, object)  # noqa: N815  (list[Device], dict[str, str])
    busyChanged = Signal(bool)  # noqa: N815

    def __init__(self, service: DeviceService) -> None:
        super().__init__()
        self._service = service

    @Slot()
    def drain(self) -> None:
        self._service._drain(self)


class DeviceService(QObject):
    """Cihaz listesini, hataları ve renk komutlarını arayüze sunan servis."""

    devicesChanged = Signal(list)  # noqa: N815
    errorsChanged = Signal(dict)  # noqa: N815
    busyChanged = Signal(bool)  # noqa: N815
    _wake = Signal()

    def __init__(
        self,
        manager: DeviceManager,
        poll_interval_ms: int = 5000,
        parent: QObject | None = None,
        *,
        threaded: bool = True,
    ) -> None:
        super().__init__(parent)
        self._manager = manager
        self._threaded = threaded
        self._devices: list[Device] = []
        self._errors: dict[str, str] = {}
        self._errors_emitted = False
        self._busy = False
        self._started = False

        # Bekleyen komutlar (ana iş parçacığı yazar, işçi okur).
        self._lock = threading.Lock()
        self._ops: dict[OpKey, Callable[[], None]] = {}
        self._frames: dict[FrameKey, list[Color]] = {}
        self._wake_pending = False

        # Yalnızca işçide kullanılan durum.
        self._connect_errors: dict[str, str] = {}
        self._last_connect_try = 0.0

        self._poll_timer = QTimer(self)
        self._poll_timer.setInterval(max(250, poll_interval_ms))
        self._poll_timer.timeout.connect(self._poll)

        self._emit_timer = QTimer(self)
        self._emit_timer.setSingleShot(True)
        self._emit_timer.timeout.connect(self._emit_devices)
        self._last_emit = 0.0

        self._worker = _Worker(self)
        self._worker.snapshotReady.connect(self._on_snapshot)
        self._worker.busyChanged.connect(self._set_busy)
        self._thread: QThread | None = None
        if threaded:
            self._thread = QThread(self)
            self._thread.setObjectName("JustLED-DeviceWorker")
            self._worker.moveToThread(self._thread)
            self._wake.connect(self._worker.drain)
        else:
            self._sync_timer = QTimer(self)
            self._sync_timer.setSingleShot(True)
            self._sync_timer.setInterval(0)
            self._sync_timer.timeout.connect(self.process_pending)
            self._wake.connect(self._sync_timer.start)

    # --- Durum ---------------------------------------------------------
    @property
    def manager(self) -> DeviceManager:
        return self._manager

    @property
    def threaded(self) -> bool:
        return self._threaded

    def devices(self) -> list[Device]:
        """Son cihaz anlık görüntüsü."""
        return list(self._devices)

    def device(self, device_id: str) -> Device | None:
        return next((d for d in self._devices if d.id == device_id), None)

    def errors(self) -> dict[str, str]:
        """Arka uç adı -> Türkçe hata mesajı."""
        return dict(self._errors)

    def is_ready(self) -> bool:
        """İlk bağlantı denemesi sonuçlandıysa True."""
        return self._errors_emitted

    def is_busy(self) -> bool:
        return self._busy

    # --- Yaşam döngüsü ---------------------------------------------------
    def start(self) -> None:
        """Arka uçlara bağlanır, cihazları yükler ve yoklamayı başlatır."""
        if self._started:
            return
        self._started = True
        if self._thread is not None:
            self._thread.start()
        self._enqueue(("connect",), self._do_connect, immediate=True)
        self._poll_timer.start()

    def stop(self) -> None:
        """Yoklamayı durdurur, iş parçacığını kapatır ve bağlantıları keser."""
        self._poll_timer.stop()
        self._emit_timer.stop()
        with self._lock:
            self._ops.clear()
            self._frames.clear()
        if self._thread is not None and self._thread.isRunning():
            self._thread.quit()
            if not self._thread.wait(STOP_TIMEOUT_MS):
                log.warning("Cihaz iş parçacığı zamanında durmadı")
        if self._started:
            self._manager.disconnect_all()
        self._started = False

    # --- Komutlar --------------------------------------------------------
    def refresh(self) -> None:
        """Cihaz listesini yeniden okur."""
        self._enqueue(("refresh",), lambda: self._do_refresh(busy=True), immediate=True)

    def reconnect(self) -> None:
        """Tüm arka uçlara yeniden bağlanır."""
        with self._lock:
            self._ops.pop(("refresh",), None)
        self._enqueue(("reconnect",), self._do_reconnect, immediate=True)

    def set_color(self, device_id: str, color: Color, zone_index: int | None = None) -> None:
        """Bir cihazı (veya bölgesini) tek renge boyar."""
        with self._lock:
            if zone_index is None:
                for key in [k for k in self._frames if k[0] == device_id]:
                    del self._frames[key]
            else:
                self._frames.pop((device_id, zone_index), None)
        self._enqueue(
            ("color", device_id, zone_index),
            lambda: self._manager.set_color(device_id, color, zone_index),
            immediate=True,
        )
        self._apply_local(device_id, zone_index, lambda zone: [color] * zone.led_count)

    def set_all(self, color: Color) -> None:
        """Tüm cihazları tek renge boyar; bekleyen renk komutlarını geçersiz kılar."""
        with self._lock:
            for key in [k for k in self._ops if k[0] == "color"]:
                del self._ops[key]
            self._frames.clear()
        self._enqueue(("all",), lambda: self._do_set_all(color), immediate=True)
        for device in list(self._devices):
            self._apply_local(device.id, None, lambda zone: [color] * zone.led_count, emit=False)
        self._schedule_emit()

    def set_zone_colors(self, device_id: str, zone_index: int, colors: list[Color]) -> None:
        """Bir bölgeye LED renk karesi gönderir (bekleyen eski kare atılır)."""
        self.set_frame({(device_id, zone_index): colors})

    def set_frame(self, frames: dict[FrameKey, list[Color]]) -> None:
        """Birden çok bölge karesini toplu gönderir; en son kare kazanır."""
        if not frames:
            return
        with self._lock:
            for key, colors in frames.items():
                self._frames[key] = list(colors)
        self._kick(immediate=False)
        for (device_id, zone_index), colors in frames.items():
            self._apply_local(device_id, zone_index, lambda _z, c=colors: list(c), emit=False)
        self._schedule_emit()

    def process_pending(self) -> None:
        """Bekleyen komutları hemen yürütür (yalnızca threaded=False)."""
        if not self._threaded:
            self._drain(self._worker)

    # --- Kuyruk ----------------------------------------------------------
    def _enqueue(self, key: OpKey, op: Callable[[], None], immediate: bool) -> None:
        with self._lock:
            self._ops.pop(key, None)  # aynı anahtar sona taşınır
            self._ops[key] = op
        self._kick(immediate)

    def _kick(self, immediate: bool) -> None:
        if not self._threaded:
            if immediate and self._started:
                self.process_pending()
            elif self._started:
                self._wake.emit()
            return
        with self._lock:
            if self._wake_pending:
                return
            self._wake_pending = True
        self._wake.emit()

    def _drain(self, worker: _Worker) -> None:
        """Bekleyen tüm komutları sırayla yürütür (işçi iş parçacığında)."""
        while True:
            with self._lock:
                self._wake_pending = False
                ops = list(self._ops.values())
                frames = self._frames
                self._ops = {}
                self._frames = {}
            if not ops and not frames:
                return
            for op in ops:
                try:
                    op()
                except Exception as exc:  # komut hataları uygulamayı düşürmemeli
                    log.warning("Cihaz komutu başarısız: %s", exc)
            for (device_id, zone_index), colors in frames.items():
                try:
                    backend, native_id = self._manager._route(device_id)
                    backend.set_zone_colors(native_id, zone_index, colors)
                except Exception as exc:
                    log.debug("Kare gönderilemedi (%s/%s): %s", device_id, zone_index, exc)

    # --- İşçi tarafı işlemler ------------------------------------------
    def _do_connect(self) -> None:
        self._worker.busyChanged.emit(True)
        try:
            failures = self._manager.connect_all()
            self._last_connect_try = time.monotonic()
            self._connect_errors = {name: str(exc) for name, exc in failures.items()}
            self._publish()
        finally:
            self._worker.busyChanged.emit(False)

    def _do_reconnect(self) -> None:
        self._worker.busyChanged.emit(True)
        try:
            for backend in self._manager.backends:
                if backend.connected:
                    try:
                        backend.disconnect()
                    except Exception as exc:
                        log.debug("Bağlantı kesilemedi (%s): %s", backend.name, exc)
        finally:
            self._worker.busyChanged.emit(False)
        self._do_connect()

    def _do_set_all(self, color: Color) -> None:
        """Her cihazı ayrı dener; biri hata verse de diğerleri boyanır."""
        for backend in self._manager.backends:
            if not backend.connected:
                continue
            try:
                devices = backend.list_devices()
            except Exception as exc:
                log.warning("Cihazlar okunamadı (%s): %s", backend.name, exc)
                continue
            for device in devices:
                if not device.zones:
                    continue
                try:
                    backend.set_color(device.native_id, color)
                except Exception as exc:
                    log.warning("Renk ayarlanamadı (%s): %s", device.id, exc)

    def _retry_failed(self) -> None:
        """Bağlanamamış arka uçlara aralıklarla yeniden bağlanmayı dener."""
        if time.monotonic() - self._last_connect_try < RECONNECT_INTERVAL_S:
            return
        self._last_connect_try = time.monotonic()
        for backend in self._manager.backends:
            if backend.connected:
                continue
            try:
                backend.connect()
                self._connect_errors.pop(backend.name, None)
            except Exception as exc:
                self._connect_errors[backend.name] = str(exc)

    def _do_refresh(self, busy: bool = False) -> None:
        if busy:
            self._worker.busyChanged.emit(True)
        try:
            self._retry_failed()
            self._publish()
        finally:
            if busy:
                self._worker.busyChanged.emit(False)

    def _publish(self) -> None:
        devices = self._manager.refresh()
        errors = dict(self._connect_errors)
        for name, exc in self._manager.last_errors.items():
            errors[name] = str(exc)
        self._worker.snapshotReady.emit(devices, errors)

    def _poll(self) -> None:
        with self._lock:
            already = ("refresh",) in self._ops or ("poll",) in self._ops
        if not already:
            self._enqueue(("poll",), self._do_refresh, immediate=True)

    # --- Ana iş parçacığı ----------------------------------------------
    @Slot(object, object)
    def _on_snapshot(self, devices: list[Device], errors: dict[str, str]) -> None:
        with self._lock:
            pending = dict(self._frames)
        self._devices = list(devices)
        # Henüz gönderilmemiş kareler yeni görüntüde de görünsün.
        for (device_id, zone_index), colors in pending.items():
            self._apply_local(device_id, zone_index, lambda _z, c=colors: list(c), emit=False)
        first = not self._errors_emitted
        if first or errors != self._errors:
            self._errors_emitted = True
            self._errors = dict(errors)
            self.errorsChanged.emit(self.errors())
        self._emit_devices()

    @Slot(bool)
    def _set_busy(self, busy: bool) -> None:
        if busy != self._busy:
            self._busy = busy
            self.busyChanged.emit(busy)

    def _apply_local(
        self,
        device_id: str,
        zone_index: int | None,
        colors_for: Callable[[Zone], list[Color]],
        emit: bool = True,
    ) -> None:
        """Önbellekteki cihazın bölge renklerini iyimser biçimde günceller."""
        for index, device in enumerate(self._devices):
            if device.id != device_id:
                continue
            zones = list(device.zones)
            targets = range(len(zones)) if zone_index is None else [zone_index]
            changed = False
            for zi in targets:
                if not 0 <= zi < len(zones):
                    continue
                new_colors = colors_for(zones[zi])
                if len(new_colors) != zones[zi].led_count or new_colors == zones[zi].colors:
                    continue
                zones[zi] = dataclasses.replace(zones[zi], colors=new_colors)
                changed = True
            if changed:
                self._devices[index] = dataclasses.replace(device, zones=zones)
                if emit:
                    self._schedule_emit()
            return

    def _schedule_emit(self) -> None:
        if self._emit_timer.isActive():
            return
        elapsed_ms = (time.monotonic() - self._last_emit) * 1000
        if elapsed_ms >= EMIT_INTERVAL_MS:
            self._emit_devices()
        else:
            self._emit_timer.start(int(EMIT_INTERVAL_MS - elapsed_ms) + 1)

    def _emit_devices(self) -> None:
        self._emit_timer.stop()
        self._last_emit = time.monotonic()
        self.devicesChanged.emit(self.devices())
