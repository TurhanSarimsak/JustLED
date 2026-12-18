"""OpenRGB ve PawnIO ikililerini indirip vendor/ altına yerleştirir.

Kullanım:
    python scripts/fetch_openrgb.py          # eksikse indir
    python scripts/fetch_openrgb.py --force  # her şeyi yeniden indir

Yalnızca standart kütüphane kullanır. URL'ler ve SHA-256 özetleri sabitlenmiştir;
özet tutmazsa betik hata verir ve hiçbir şey yazmaz.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import tempfile
import urllib.request
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VENDOR = ROOT / "vendor"
OPENRGB_DIR = VENDOR / "openrgb"
PAWNIO_DIR = VENDOR / "pawnio"
VERSIONS_FILE = VENDOR / "VERSIONS.json"

OPENRGB = {
    "version": "1.1",
    "url": "https://codeberg.org/OpenRGB/OpenRGB/releases/download/release_1.1/"
    "OpenRGB_1.1_Windows_64_8e16de2.zip",
    "sha256": "63291726c6fc84eb479ef2ee752e97e1187f6ce9c49fd27eee40ded588a8172a",
}
# Resmi zip LICENSE içermiyor; GPL-2.0 metnini aynı etiketten alıyoruz.
OPENRGB_LICENSE = {
    "url": "https://codeberg.org/OpenRGB/OpenRGB/raw/tag/release_1.1/LICENSE",
    "sha256": "7687b2f71c25336b0273f5c175286ebbc12d89add925b2f6c333e51fa3b1782d",
}
PAWNIO = {
    "version": "2.2.0",
    "url": "https://github.com/namazso/PawnIO.Setup/releases/download/2.2.0/PawnIO_setup.exe",
    "sha256": "1f519a22e47187f70a1379a48ca604981c4fcf694f4e65b734aaa74a9fba3032",
}
USER_AGENT = "JustLED-fetch/1.0"


def download(url: str, expected_sha256: str, dest: Path) -> None:
    """URL'yi indirir, SHA-256 doğrular ve dest'e yazar."""
    print(f"İndiriliyor: {url}")
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    digest = hashlib.sha256()
    tmp = dest.with_suffix(dest.suffix + ".part")
    with urllib.request.urlopen(request, timeout=60) as response, tmp.open("wb") as out:
        while chunk := response.read(1 << 16):
            digest.update(chunk)
            out.write(chunk)
    actual = digest.hexdigest()
    if actual != expected_sha256:
        tmp.unlink(missing_ok=True)
        raise SystemExit(
            f"SHA-256 uyuşmuyor: {url}\n  beklenen {expected_sha256}\n  gelen    {actual}"
        )
    tmp.replace(dest)


def extract_openrgb(zip_path: Path, target: Path) -> None:
    """Zip içindeki tek üst klasörü atarak içeriği target'a açar."""
    staging = target.with_name(target.name + ".tmp")
    shutil.rmtree(staging, ignore_errors=True)
    staging.mkdir(parents=True)
    with zipfile.ZipFile(zip_path) as archive:
        for info in archive.infolist():
            parts = Path(info.filename).parts[1:]  # "OpenRGB Windows 64-bit/" önekini at
            if not parts or info.is_dir():
                continue
            if any(p in ("..", "") or ":" in p for p in parts):
                raise SystemExit(f"Güvensiz zip girdisi: {info.filename}")
            out = staging.joinpath(*parts)
            out.parent.mkdir(parents=True, exist_ok=True)
            with archive.open(info) as src, out.open("wb") as dst:
                shutil.copyfileobj(src, dst)
    if not (staging / "OpenRGB.exe").is_file():
        raise SystemExit("Zip içinde OpenRGB.exe bulunamadı")
    shutil.rmtree(target, ignore_errors=True)
    staging.replace(target)


def read_versions() -> dict:
    try:
        return json.loads(VERSIONS_FILE.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def is_current(versions: dict) -> bool:
    """vendor/ içeriği sabitlenen sürümlerle eşleşiyorsa True."""
    return (
        versions.get("openrgb", {}).get("sha256") == OPENRGB["sha256"]
        and versions.get("pawnio", {}).get("sha256") == PAWNIO["sha256"]
        and (OPENRGB_DIR / "OpenRGB.exe").is_file()
        and (OPENRGB_DIR / "LICENSE").is_file()
        and (PAWNIO_DIR / "PawnIO_setup.exe").is_file()
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="OpenRGB + PawnIO'yu vendor/ altına indirir")
    parser.add_argument("--force", action="store_true", help="Var olsa da yeniden indir")
    args = parser.parse_args(argv)

    if not args.force and is_current(read_versions()):
        print(f"Güncel: OpenRGB {OPENRGB['version']}, PawnIO {PAWNIO['version']} ({VENDOR})")
        return 0

    VENDOR.mkdir(exist_ok=True)
    with tempfile.TemporaryDirectory(dir=VENDOR) as tmp_name:
        tmp = Path(tmp_name)
        zip_path = tmp / "openrgb.zip"
        download(OPENRGB["url"], OPENRGB["sha256"], zip_path)
        license_path = tmp / "LICENSE"
        download(OPENRGB_LICENSE["url"], OPENRGB_LICENSE["sha256"], license_path)
        pawnio_path = tmp / "PawnIO_setup.exe"
        download(PAWNIO["url"], PAWNIO["sha256"], pawnio_path)

        extract_openrgb(zip_path, OPENRGB_DIR)
        shutil.copyfile(license_path, OPENRGB_DIR / "LICENSE")
        PAWNIO_DIR.mkdir(exist_ok=True)
        shutil.copyfile(pawnio_path, PAWNIO_DIR / "PawnIO_setup.exe")

    VERSIONS_FILE.write_text(
        json.dumps({"openrgb": OPENRGB, "pawnio": PAWNIO}, indent=2) + "\n", encoding="utf-8"
    )
    print(f"Tamam: OpenRGB {OPENRGB['version']}, PawnIO {PAWNIO['version']} -> {VENDOR}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
