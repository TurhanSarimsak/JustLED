# -*- mode: python ; coding: utf-8 -*-
# JustLED PyInstaller spec (onedir, pencereli).
#
# Çalıştırma (depo kökünden):
#   .venv\Scripts\python.exe -m PyInstaller packaging\justled.spec --noconfirm
# Çıktı:
#   dist\JustLED\JustLED.exe
#   dist\JustLED\openrgb\OpenRGB.exe   (vendor\openrgb varsa kopyalanır)
#
# Not: PyInstaller 6 "datas" öğelerini _internal\ altına koyar; justled.openrgb_runtime ise
# OpenRGB'yi <JustLED.exe klasörü>\openrgb\OpenRGB.exe yolunda arar. Bu yüzden OpenRGB,
# COLLECT'ten sonra aşağıdaki son adımda doğrudan dist\JustLED\openrgb\ içine kopyalanır.

import json
import re
import shutil
from pathlib import Path

from PyInstaller.utils.hooks import collect_submodules
from PyInstaller.utils.win32.versioninfo import (
    FixedFileInfo,
    StringFileInfo,
    StringStruct,
    StringTable,
    VarFileInfo,
    VarStruct,
    VSVersionInfo,
)

ROOT = Path(SPECPATH).resolve().parent  # noqa: F821 (SPECPATH PyInstaller tarafından tanımlanır)
SRC = ROOT / "src"
PACKAGING = ROOT / "packaging"
VENDOR_OPENRGB = ROOT / "vendor" / "openrgb"
VENDOR_VERSIONS = ROOT / "vendor" / "VERSIONS.json"
APP_NAME = "JustLED"


def read_version() -> str:
    text = (SRC / "justled" / "__init__.py").read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', text, re.MULTILINE)
    if not match:
        raise SystemExit("justled.__version__ bulunamadı")
    return match.group(1)


VERSION = read_version()
_nums = [int(p) for p in re.findall(r"\d+", VERSION)[:4]]
VERSION_TUPLE = tuple((_nums + [0, 0, 0, 0])[:4])

version_info = VSVersionInfo(
    ffi=FixedFileInfo(filevers=VERSION_TUPLE, prodvers=VERSION_TUPLE),
    kids=[
        StringFileInfo(
            [
                StringTable(
                    "041F04B0",  # Türkçe, Unicode
                    [
                        StringStruct("CompanyName", "JustLED"),
                        StringStruct("FileDescription", "JustLED - RGB/LED kontrol merkezi"),
                        StringStruct("FileVersion", VERSION),
                        StringStruct("InternalName", APP_NAME),
                        StringStruct("OriginalFilename", f"{APP_NAME}.exe"),
                        StringStruct("ProductName", APP_NAME),
                        StringStruct("ProductVersion", VERSION),
                    ],
                )
            ]
        ),
        VarFileInfo([VarStruct("Translation", [0x041F, 1200])]),
    ],
)

# Uygulamanın kullanmadığı büyük Qt modülleri (boyutu küçük tutmak için).
QT_EXCLUDES = [
    "PySide6.QtWebEngineCore",
    "PySide6.QtWebEngineWidgets",
    "PySide6.QtWebEngineQuick",
    "PySide6.QtWebChannel",
    "PySide6.QtWebSockets",
    "PySide6.QtWebView",
    "PySide6.QtPdf",
    "PySide6.QtPdfWidgets",
    "PySide6.Qt3DCore",
    "PySide6.Qt3DRender",
    "PySide6.Qt3DInput",
    "PySide6.Qt3DLogic",
    "PySide6.Qt3DAnimation",
    "PySide6.Qt3DExtras",
    "PySide6.QtMultimedia",
    "PySide6.QtMultimediaWidgets",
    "PySide6.QtSpatialAudio",
    "PySide6.QtQml",
    "PySide6.QtQuick",
    "PySide6.QtQuick3D",
    "PySide6.QtQuickControls2",
    "PySide6.QtQuickWidgets",
    "PySide6.QtCharts",
    "PySide6.QtDataVisualization",
    "PySide6.QtGraphs",
    "PySide6.QtGraphsWidgets",
    "PySide6.QtBluetooth",
    "PySide6.QtNfc",
    "PySide6.QtPositioning",
    "PySide6.QtLocation",
    "PySide6.QtSensors",
    "PySide6.QtSerialPort",
    "PySide6.QtSerialBus",
    "PySide6.QtSql",
    "PySide6.QtTest",
    "PySide6.QtDesigner",
    "PySide6.QtHelp",
    "PySide6.QtUiTools",
    "PySide6.QtRemoteObjects",
    "PySide6.QtScxml",
    "PySide6.QtStateMachine",
    "PySide6.QtTextToSpeech",
    "PySide6.QtHttpServer",
    "PySide6.QtOpenGL",
    "PySide6.QtOpenGLWidgets",
    "PySide6.QtSvgWidgets",
    "PySide6.QtAxContainer",
]
PY_EXCLUDES = ["tkinter", "_tkinter", "pydoc_data", "lib2to3", "test", "pytest", "pytestqt"]

# Gizli bağımlılıklar: dinamik içe aktarılan justled modülleri + openrgb-python.
hiddenimports = collect_submodules("justled") + collect_submodules("openrgb")

# Toplanan ikili dosyalardan elenecek büyük Qt DLL/eklentileri (ad parçası, küçük harf).
BINARY_DROP = (
    "opengl32sw.dll",  # ~20 MB yazılım OpenGL; Widgets uygulaması için gereksiz
    "qt6webengine",
    "qtwebengineprocess",
    "qt6pdf",
    "qt6quick",
    "qt6qml",
    "qt6multimedia",
    "qt63d",
    "qt6charts",
    "qt6datavisualization",
    "qt6graphs",
    "qt6virtualkeyboard",
    "qpdf.dll",
    "qtvirtualkeyboardplugin",
    "ffmpegmediaplugin",
    "windowsmediaplugin",
    "avcodec",
    "avformat",
    "avutil",
    "swresample",
    "swscale",
)
DATA_DROP = (
    "qtwebengine_locales",
    "qtwebengine_resources",
    "qtwebengine_devtools",
    "icudtl.dat",
)

a = Analysis(  # noqa: F821
    [str(PACKAGING / "launcher.py")],
    pathex=[str(SRC)],
    binaries=[],
    datas=[],
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=QT_EXCLUDES + PY_EXCLUDES,
    noarchive=False,
    optimize=1,
)


def _keep(entry, drops) -> bool:
    name = entry[0].replace("\\", "/").lower()
    return not any(d in name for d in drops)


a.binaries = [b for b in a.binaries if _keep(b, BINARY_DROP)]
# Qt çeviri dosyalarından yalnızca Türkçe ve İngilizce kalsın.
a.datas = [
    d
    for d in a.datas
    if _keep(d, DATA_DROP)
    and not (
        "/translations/" in d[0].replace("\\", "/").lower()
        and d[0].lower().endswith(".qm")
        and not re.search(r"_(tr|en)\.qm$", d[0].lower())
    )
]

pyz = PYZ(a.pure)  # noqa: F821

icon_path = PACKAGING / "justled.ico"

exe = EXE(  # noqa: F821
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name=APP_NAME,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=False,
    disable_windowed_traceback=False,
    icon=str(icon_path) if icon_path.exists() else None,
    version=version_info,
)

coll = COLLECT(  # noqa: F821
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    name=APP_NAME,
)

# --- Son adım: paketlenmiş OpenRGB'yi dist\JustLED\openrgb\ içine kopyala --------------------
_dist_app = Path(DISTPATH) / APP_NAME  # noqa: F821 (DISTPATH PyInstaller tarafından tanımlanır)
_dist_openrgb = _dist_app / "openrgb"
if _dist_openrgb.exists():
    shutil.rmtree(_dist_openrgb)
if (VENDOR_OPENRGB / "OpenRGB.exe").exists():
    shutil.copytree(VENDOR_OPENRGB, _dist_openrgb)
    if VENDOR_VERSIONS.exists():
        shutil.copy2(VENDOR_VERSIONS, _dist_openrgb / "VERSIONS.json")
    print(f"[justled.spec] OpenRGB kopyalandı -> {_dist_openrgb}")
else:
    print(
        "[justled.spec] UYARI: vendor\\openrgb\\OpenRGB.exe yok; OpenRGB paketlenmedi. "
        "Önce 'python scripts\\fetch_openrgb.py' çalıştırın."
    )

# Lisans/bildirim dosyaları uygulama klasörüne.
_notices = PACKAGING / "THIRD_PARTY_NOTICES.md"
if _notices.exists():
    shutil.copy2(_notices, _dist_app / "THIRD_PARTY_NOTICES.md")
_license = ROOT / "LICENSE"
if _license.exists():
    shutil.copy2(_license, _dist_app / "LICENSE.txt")

print(f"[justled.spec] JustLED {VERSION} -> {_dist_app}")
