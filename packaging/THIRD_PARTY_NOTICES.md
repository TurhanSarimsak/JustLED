# Üçüncü Taraf Bildirimleri / Third-Party Notices

JustLED kurulumu aşağıdaki üçüncü taraf bileşenlerini içerir veya kurar. Her bileşen kendi
lisansına tabidir. Paketlenen kesin sürümler `openrgb\VERSIONS.json` dosyasında da yazılıdır.

The JustLED installer bundles or installs the third-party components below. Each component is
subject to its own license. The exact bundled versions are also listed in `openrgb\VERSIONS.json`.

---

## OpenRGB 1.1

- Konum / Location: `openrgb\` (resmi Windows x64 sürümü, değiştirilmeden dağıtılır /
  official Windows x64 release, redistributed unmodified)
- İkili / Binary: `OpenRGB_1.1_Windows_64_8e16de2.zip` —
  <https://codeberg.org/OpenRGB/OpenRGB/releases/tag/release_1.1>
- Lisans / License: **GNU General Public License v2.0** — tam metin / full text:
  `openrgb\LICENSE`
- Kaynak kodu / Source code (bu sürümün tam karşılığı / exact corresponding source,
  commit `8e16de2`):
  - <https://codeberg.org/OpenRGB/OpenRGB/src/tag/release_1.1>
  - Arşiv / Archive: <https://codeberg.org/OpenRGB/OpenRGB/archive/release_1.1.tar.gz>
- GPL-2.0 §3 gereği, bu kaynak kodunun bir kopyasını, dağıtımdan itibaren en az üç yıl
  süreyle proje deposundaki "issues" bölümü üzerinden talep edebilirsiniz.
  Per GPL-2.0 §3, you may request a copy of this source code via the project's issue tracker
  for at least three years from distribution.
- OpenRGB'nin kendi paketiyle gelen Qt 6 DLL'leri (LGPL-3.0) aynı klasördedir.
  The Qt 6 DLLs shipped inside the OpenRGB package (LGPL-3.0) are in the same folder.

JustLED, OpenRGB'yi ayrı bir süreç olarak çalıştırır ve onunla yalnızca OpenRGB SDK ağ
protokolü (TCP 6742) üzerinden konuşur. / JustLED runs OpenRGB as a separate process and only
communicates with it over the OpenRGB SDK network protocol (TCP 6742).

## PawnIO 2.2.0 (isteğe bağlı sürücü / optional driver)

- Kurulum sırasında "RAM/anakart RGB desteği" seçiliyse `PawnIO_setup.exe -install -silent`
  ile kurulur; kurulum dosyası değiştirilmeden dağıtılır.
  Installed with `PawnIO_setup.exe -install -silent` when the "RAM/motherboard RGB support"
  task is selected; the setup file is redistributed unmodified.
- Kaynak / Source: <https://github.com/namazso/PawnIO> ·
  İkili / Binary: <https://github.com/namazso/PawnIO.Setup/releases/tag/2.2.0>
- Lisans / License: **GNU General Public License v2.0 or later** (with the special exception
  described in the PawnIO README). Web: <https://pawnio.eu>
- JustLED kaldırıldığında PawnIO kaldırılmaz (başka programlar da kullanabilir).
  Uninstalling JustLED does not remove PawnIO (other programs may use it).

## Qt for Python (PySide6) / Qt 6

- Konum / Location: `_internal\PySide6\`, `_internal\shiboken6\`
- Lisans / License: **GNU Lesser General Public License v3.0** (LGPL-3.0)
  - <https://www.gnu.org/licenses/lgpl-3.0.html> · <https://doc.qt.io/qt-6/lgpl.html>
- Kaynak / Source: <https://code.qt.io/cgit/pyside/pyside-setup.git/> ·
  <https://download.qt.io/official_releases/QtForPython/>
- Qt kütüphaneleri ayrı DLL dosyaları olarak dinamik bağlanır; kullanıcı bunları uyumlu
  sürümlerle değiştirebilir. / Qt libraries are dynamically linked as separate DLLs and may be
  replaced by the user with compatible versions.

## openrgb-python

- Konum / Location: `_internal\` (Python paketi `openrgb`)
- Lisans / License: **GNU General Public License v3.0** (GPL-3.0)
- Kaynak / Source: <https://github.com/jath03/openrgb-python>

## Python 3.12

- Lisans / License: **Python Software Foundation License Version 2**
- <https://docs.python.org/3/license.html>
- Python ile gelen OpenSSL (Apache-2.0), libffi (MIT), zlib, bzip2, xz, SQLite gibi
  bileşenlerin bildirimleri aynı sayfada yer alır. / Notices for bundled components such as
  OpenSSL (Apache-2.0), libffi (MIT), zlib, bzip2, xz and SQLite are on the same page.

## PyInstaller önyükleyicisi / PyInstaller bootloader

- Lisans / License: GPL-2.0 with the PyInstaller bootloader exception (paketlenmiş
  uygulamaların lisansını etkilemez / does not affect the license of bundled apps).
- <https://github.com/pyinstaller/pyinstaller/blob/develop/COPYING.txt>
