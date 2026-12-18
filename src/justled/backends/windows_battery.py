"""Windows Bluetooth cihazlarının pil seviyesini okuyan arka uç (LED yok)."""

from __future__ import annotations

import sys
from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from justled.core.backend import Backend, BackendError
from justled.core.color import Color
from justled.core.models import Battery, BatteryState, Device, DeviceType

# Sistem (dahili) cihazlarının ortak konteyner kimliği; gruplamada kullanılmaz.
SYSTEM_CONTAINER = "{00000000-0000-0000-ffff-ffffffffffff}"

# Windows cihaz sınıfı GUID'leri -> cihaz türü (dil bağımsız ipucu).
_CLASS_HINTS: dict[str, DeviceType] = {
    "{4d36e96b-e325-11ce-bfc1-08002be10318}": DeviceType.KEYBOARD,
    "{4d36e96f-e325-11ce-bfc1-08002be10318}": DeviceType.MOUSE,
    "{d61ca365-5af4-4486-998b-9db4734c6ca3}": DeviceType.GAMEPAD,  # XnaComposite
    "{4d36e96c-e325-11ce-bfc1-08002be10318}": DeviceType.HEADSET,  # MEDIA
    "{c166523c-fe0c-4a94-a586-f1a80cfbbf3e}": DeviceType.HEADSET,  # AudioEndpoint
}

# Ada göre tahmin; sıra önemli (daha belirgin olan önce).
_NAME_HINTS: tuple[tuple[DeviceType, tuple[str, ...]], ...] = (
    (DeviceType.GAMEPAD, ("controller", "gamepad", "xbox", "dualsense", "dualshock", "joy-con")),
    (DeviceType.MOUSE, ("mouse", "fare", "trackball", "mx master", "mx anywhere")),
    (DeviceType.KEYBOARD, ("keyboard", "klavye", "keys")),
    (
        DeviceType.HEADSET,
        (
            "headset",
            "headphone",
            "kulaklık",
            "buds",
            "airpods",
            "earbud",
            "hands-free",
            "wh-",
            "wf-",
        ),
    ),
    (DeviceType.SPEAKER, ("speaker", "hoparlör", "soundbar", "boombox")),
)


@dataclass(frozen=True, slots=True)
class BatteryRecord:
    """İşletim sisteminden okunan ham cihaz kaydı."""

    native_id: str
    name: str
    level: int | None
    connected: bool = True
    charging: bool | None = None
    vendor: str = ""
    class_of_device: int | None = None
    appearance: int | None = None
    class_guids: tuple[str, ...] = field(default_factory=tuple)
    hint_names: tuple[str, ...] = field(default_factory=tuple)


BatteryProvider = Callable[[], list[BatteryRecord]]


def _type_from_cod(cod: int) -> DeviceType | None:
    """Bluetooth Class of Device değerinden tür tahmini."""
    major = (cod >> 8) & 0x1F
    minor = (cod >> 2) & 0x3F
    if major == 0x05:  # Peripheral
        if (minor >> 4) & 0b10:
            return DeviceType.MOUSE
        if (minor >> 4) & 0b01:
            return DeviceType.KEYBOARD
        if (minor & 0x0F) in (0x01, 0x02):
            return DeviceType.GAMEPAD
    if major == 0x04:  # Audio/Video
        if minor in (0x01, 0x02, 0x06):
            return DeviceType.HEADSET
        if minor in (0x05, 0x07):
            return DeviceType.SPEAKER
    return None


def _type_from_appearance(appearance: int) -> DeviceType | None:
    """Bluetooth LE Appearance değerinden tür tahmini."""
    category, sub = appearance >> 6, appearance & 0x3F
    if category == 0x0F:  # HID
        return {
            0x01: DeviceType.KEYBOARD,
            0x02: DeviceType.MOUSE,
            0x03: DeviceType.GAMEPAD,
            0x04: DeviceType.GAMEPAD,
        }.get(sub)
    if category == 0x25:  # Wearable audio
        return DeviceType.HEADSET
    if category == 0x21:  # Audio sink
        return DeviceType.SPEAKER
    return None


def _type_from_names(names: Iterable[str]) -> DeviceType | None:
    lowered = " ".join(names).casefold()
    for device_type, words in _NAME_HINTS:
        if any(word in lowered for word in words):
            return device_type
    return None


def guess_device_type(record: BatteryRecord) -> DeviceType:
    """CoD, Appearance, sınıf GUID'i ve ada bakarak cihaz türünü tahmin eder."""
    if record.class_of_device is not None and (found := _type_from_cod(record.class_of_device)):
        return found
    if record.appearance is not None and (found := _type_from_appearance(record.appearance)):
        return found
    if found := _type_from_names((record.name,)):
        return found
    # Sıra önemli: fareler çoğu zaman klavye, gamepad'ler ses sınıfı da taşır.
    hinted = {_CLASS_HINTS.get(guid.casefold()) for guid in record.class_guids}
    for device_type in (
        DeviceType.GAMEPAD,
        DeviceType.MOUSE,
        DeviceType.KEYBOARD,
        DeviceType.HEADSET,
    ):
        if device_type in hinted:
            return device_type
    return _type_from_names(record.hint_names) or DeviceType.OTHER


def battery_from_record(record: BatteryRecord) -> Battery | None:
    """Ham kayıttan pil bilgisini üretir; seviye bilinmiyor/aralık dışıysa None."""
    level = record.level
    if level is None or not 0 <= level <= 100:
        return None
    if record.charging is None:
        state = BatteryState.UNKNOWN
    elif record.charging:
        state = BatteryState.FULL if level == 100 else BatteryState.CHARGING
    else:
        state = BatteryState.DISCHARGING
    return Battery(level, state)


# --- Windows SetupAPI üzerinden okuma (ctypes, yönetici izni gerekmez) -------------------------

_GENERIC_DEVICE = "{a45c254e-df1c-4efd-8020-67d146a850e0}"
_PKEY_BATTERY = ("{104ea319-6ee2-4701-bd47-8ddbf425bbe5}", 2)  # DEVPKEY_Bluetooth_Battery
_PKEY_CONNECTED = ("{83da6326-97a6-4088-9453-a1923f573b29}", 15)
_PKEY_FRIENDLY_NAME = (_GENERIC_DEVICE, 14)
_PKEY_DEVICE_DESC = (_GENERIC_DEVICE, 2)
_PKEY_MANUFACTURER = (_GENERIC_DEVICE, 13)
_PKEY_CONTAINER_ID = ("{8c7ed206-3f8a-4827-b3ab-ae9e1faefc6c}", 2)
_PKEY_CLASS_OF_DEVICE = ("{2bd67d8b-8beb-48d5-87e0-6cda3428040a}", 10)

_ROOT_PREFIXES = ("BTHENUM\\DEV_", "BTHLE\\DEV_")
_GENERIC_VENDORS = {"microsoft", "generic", ""}
_DIGCF_ALLCLASSES = 0x04
_ERROR_INSUFFICIENT_BUFFER = 122
_DN_STARTED = 0x08
_MAX_HINT_MEMBERS = 24


@dataclass(slots=True)
class _Node:
    index: int
    instance_id: str
    class_guid: str
    container: str
    battery: int | None


class _SetupApi:
    """SetupAPI/CfgMgr32 fonksiyonlarının küçük ctypes sarmalayıcısı."""

    def __init__(self) -> None:
        import ctypes
        from ctypes import wintypes

        self._ct = ctypes

        class GUID(ctypes.Structure):
            _fields_ = [
                ("Data1", wintypes.DWORD),
                ("Data2", wintypes.WORD),
                ("Data3", wintypes.WORD),
                ("Data4", ctypes.c_ubyte * 8),
            ]

        class DEVPROPKEY(ctypes.Structure):
            _fields_ = [("fmtid", GUID), ("pid", wintypes.ULONG)]

        class SP_DEVINFO_DATA(ctypes.Structure):  # noqa: N801 - Win32 adı
            _fields_ = [
                ("cbSize", wintypes.DWORD),
                ("ClassGuid", GUID),
                ("DevInst", wintypes.DWORD),
                ("Reserved", ctypes.c_size_t),
            ]

        self.GUID, self.DEVPROPKEY, self.SP_DEVINFO_DATA = GUID, DEVPROPKEY, SP_DEVINFO_DATA
        setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
        cfgmgr = ctypes.WinDLL("cfgmgr32")
        pinfo = ctypes.POINTER(SP_DEVINFO_DATA)
        dword_p = ctypes.POINTER(wintypes.DWORD)

        self.get_class_devs = setupapi.SetupDiGetClassDevsW
        self.get_class_devs.argtypes = [
            ctypes.c_void_p,
            wintypes.LPCWSTR,
            wintypes.HWND,
            wintypes.DWORD,
        ]
        self.get_class_devs.restype = ctypes.c_void_p
        self.enum_info = setupapi.SetupDiEnumDeviceInfo
        self.enum_info.argtypes = [ctypes.c_void_p, wintypes.DWORD, pinfo]
        self.enum_info.restype = wintypes.BOOL
        self.get_instance_id = setupapi.SetupDiGetDeviceInstanceIdW
        self.get_instance_id.argtypes = [
            ctypes.c_void_p,
            pinfo,
            wintypes.LPWSTR,
            wintypes.DWORD,
            dword_p,
        ]
        self.get_instance_id.restype = wintypes.BOOL
        self.get_property = setupapi.SetupDiGetDevicePropertyW
        self.get_property.argtypes = [
            ctypes.c_void_p,
            pinfo,
            ctypes.POINTER(DEVPROPKEY),
            ctypes.POINTER(wintypes.ULONG),
            ctypes.c_void_p,
            wintypes.DWORD,
            dword_p,
            wintypes.DWORD,
        ]
        self.get_property.restype = wintypes.BOOL
        self.destroy = setupapi.SetupDiDestroyDeviceInfoList
        self.destroy.argtypes = [ctypes.c_void_p]
        self.destroy.restype = wintypes.BOOL
        self.node_status = cfgmgr.CM_Get_DevNode_Status
        self.node_status.argtypes = [
            ctypes.POINTER(wintypes.ULONG),
            ctypes.POINTER(wintypes.ULONG),
            wintypes.DWORD,
            wintypes.ULONG,
        ]
        self.node_status.restype = wintypes.DWORD
        self._buffer = ctypes.create_string_buffer(1024)
        self._keys: dict[tuple[str, int], object] = {}

    def key(self, spec: tuple[str, int]) -> object:
        """DEVPROPKEY yapısını (önbellekli) üretir."""
        if spec not in self._keys:
            import uuid

            guid = self.GUID.from_buffer_copy(uuid.UUID(spec[0]).bytes_le)
            self._keys[spec] = self.DEVPROPKEY(guid, spec[1])
        return self._keys[spec]

    @staticmethod
    def guid_text(raw: bytes) -> str:
        import uuid

        return "{" + str(uuid.UUID(bytes_le=bytes(raw[:16]))) + "}"

    def instance_id(self, handle: int, info: object) -> str:
        buf = self._ct.create_unicode_buffer(512)
        if not self.get_instance_id(handle, self._ct.byref(info), buf, 512, None):
            return ""
        return buf.value

    def prop(self, handle: int, info: object, spec: tuple[str, int]) -> object:
        """Bir cihaz özelliğini okur; yoksa None."""
        ct = self._ct
        prop_type = ct.c_ulong()
        needed = ct.c_ulong()
        buf = self._buffer
        args = (handle, ct.byref(info), ct.byref(self.key(spec)), ct.byref(prop_type))
        if not self.get_property(*args, buf, len(buf), ct.byref(needed), 0):
            if ct.get_last_error() != _ERROR_INSUFFICIENT_BUFFER or needed.value > 65536:
                return None
            buf = ct.create_string_buffer(needed.value)
            if not self.get_property(*args, buf, len(buf), ct.byref(needed), 0):
                return None
        raw = buf.raw[: needed.value]
        if not raw:
            return None
        kind = prop_type.value
        if kind == 0x03:  # BYTE
            return raw[0]
        if kind in (0x05, 0x07):  # UINT16 / UINT32
            return int.from_bytes(raw, "little")
        if kind == 0x11:  # BOOLEAN
            return raw[0] != 0
        if kind == 0x12:  # STRING
            return raw.decode("utf-16-le", "ignore").rstrip("\x00")
        if kind == 0x0D:  # GUID
            return self.guid_text(raw)
        return None

    def started(self, devinst: int) -> bool:
        ct = self._ct
        status, problem = ct.c_ulong(), ct.c_ulong()
        if self.node_status(ct.byref(status), ct.byref(problem), devinst, 0) != 0:
            return False
        return bool(status.value & _DN_STARTED) and problem.value == 0


def read_bluetooth_batteries() -> list[BatteryRecord]:
    """SetupAPI ile pil bildiren Bluetooth cihazlarını okur (konteyner başına bir kayıt)."""
    api = _SetupApi()
    handle = api.get_class_devs(None, None, None, _DIGCF_ALLCLASSES)
    if handle is None or handle in (0, api._ct.c_void_p(-1).value):
        raise BackendError("Cihaz listesi alınamadı (SetupDiGetClassDevs)")
    try:
        infos: list[object] = []
        nodes: list[_Node] = []
        index = 0
        while True:
            info = api.SP_DEVINFO_DATA()
            info.cbSize = api._ct.sizeof(api.SP_DEVINFO_DATA)
            if not api.enum_info(handle, index, api._ct.byref(info)):
                break
            battery = api.prop(handle, info, _PKEY_BATTERY)
            container = api.prop(handle, info, _PKEY_CONTAINER_ID)
            nodes.append(
                _Node(
                    index=index,
                    instance_id=api.instance_id(handle, info),
                    class_guid=api.guid_text(bytes(info.ClassGuid)),
                    container=container.casefold() if isinstance(container, str) else "",
                    battery=battery if isinstance(battery, int) else None,
                )
            )
            infos.append(info)
            index += 1
        return _group_records(api, handle, infos, nodes)
    finally:
        api.destroy(handle)


def _group_records(
    api: _SetupApi, handle: int, infos: list[object], nodes: list[_Node]
) -> list[BatteryRecord]:
    by_container: dict[str, list[_Node]] = {}
    for node in nodes:
        if node.container and node.container != SYSTEM_CONTAINER:
            by_container.setdefault(node.container, []).append(node)

    groups: dict[str, list[_Node]] = {}
    for node in nodes:
        if node.battery is None:
            continue
        if node.container in by_container:
            groups.setdefault(node.container, by_container[node.container])
        else:
            groups.setdefault(node.instance_id, [node])

    def text(node: _Node, spec: tuple[str, int]) -> str:
        value = api.prop(handle, infos[node.index], spec)
        return value if isinstance(value, str) else ""

    records: list[BatteryRecord] = []
    for key, members in groups.items():
        battery_nodes = [n for n in members if n.battery is not None]
        root = next(
            (n for n in members if n.instance_id.upper().startswith(_ROOT_PREFIXES)),
            battery_nodes[0],
        )
        source = root if root.battery is not None else battery_nodes[0]
        name = text(root, _PKEY_FRIENDLY_NAME) or text(root, _PKEY_DEVICE_DESC)
        vendor = text(root, _PKEY_MANUFACTURER)
        cod = api.prop(handle, infos[root.index], _PKEY_CLASS_OF_DEVICE)
        flags = [api.prop(handle, infos[n.index], _PKEY_CONNECTED) for n in members]
        if True in flags:
            connected = True
        elif False in flags:
            connected = False
        else:
            connected = any(api.started(infos[n.index].DevInst) for n in battery_nodes)
        hint_names = tuple(
            name_
            for n in members[:_MAX_HINT_MEMBERS]
            if n is not root
            for name_ in (text(n, _PKEY_FRIENDLY_NAME) or text(n, _PKEY_DEVICE_DESC),)
            if name_
        )
        records.append(
            BatteryRecord(
                native_id=key,
                name=name or (hint_names[0] if hint_names else key),
                level=source.battery,
                connected=connected,
                vendor="" if vendor.casefold() in _GENERIC_VENDORS else vendor,
                class_of_device=cod if isinstance(cod, int) and not isinstance(cod, bool) else None,
                class_guids=tuple(sorted({n.class_guid for n in members})),
                hint_names=hint_names,
            )
        )
    return records


class WindowsBatteryBackend(Backend):
    """Eşleştirilmiş Bluetooth (Classic + LE) cihazlarının pilini gösterir."""

    name = "winbattery"
    supports_battery = True

    def __init__(self, provider: BatteryProvider | None = None) -> None:
        self._provider = provider
        self._connected = False

    def connect(self) -> None:
        if self._provider is None:
            if sys.platform != "win32":
                raise BackendError("Pil arka ucu yalnızca Windows'ta çalışır")
            self._provider = read_bluetooth_batteries
        self._connected = True

    def disconnect(self) -> None:
        self._connected = False

    @property
    def connected(self) -> bool:
        return self._connected

    def _records(self) -> list[BatteryRecord]:
        if not self._connected or self._provider is None:
            raise BackendError("Pil arka ucu bağlı değil")
        try:
            return self._provider()
        except BackendError:
            raise
        except OSError as exc:
            raise BackendError(f"Bluetooth pil bilgisi okunamadı: {exc}") from exc

    def _to_device(self, record: BatteryRecord) -> Device:
        return Device(
            backend=self.name,
            native_id=record.native_id,
            name=record.name,
            type=guess_device_type(record),
            vendor=record.vendor,
            zones=[],
            battery=battery_from_record(record),
            wireless=True,
            connected=record.connected,
        )

    def list_devices(self) -> list[Device]:
        """Pil bildiren Bluetooth cihazlarını döndürür; yoksa boş liste."""
        return [self._to_device(r) for r in self._records()]

    def set_zone_colors(self, native_id: str, zone_index: int, colors: list[Color]) -> None:
        raise BackendError("Bu cihazda LED yok")

    def read_battery(self, native_id: str) -> Battery | None:
        for record in self._records():
            if record.native_id == native_id:
                return battery_from_record(record)
        return None
