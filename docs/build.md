# Paketleme ve Kurulum Dosyası (Windows)

JustLED, son kullanıcıya **tek bir kurulum dosyası** (`JustLED-Setup-<sürüm>.exe`) olarak
dağıtılır. Bu dosya uygulamayı, **paketlenmiş OpenRGB'yi** ve isteğe bağlı olarak **PawnIO**
sürücüsünü kurar; kullanıcının OpenRGB'yi ayrıca indirmesi gerekmez.

## Hızlı başlangıç

```powershell
powershell -ExecutionPolicy Bypass -File scripts\build.ps1
```

Betik sırasıyla şunları yapar:

1. `.venv` yoksa oluşturur, `pip install -e .[dev,build]` (PyInstaller dahil) çalıştırır.
2. `vendor\openrgb\OpenRGB.exe` veya `vendor\pawnio\PawnIO_setup.exe` yoksa
   `python scripts\fetch_openrgb.py` ile sabitlenmiş sürümleri indirir (`vendor\VERSIONS.json`).
3. `packaging\justled.ico` yoksa `packaging\make_icon.py` ile üretir.
4. Testleri çalıştırır (`-SkipTests` ile atlanır).
5. PyInstaller ile `dist\JustLED\` klasörünü oluşturur (`packaging\justled.spec`).
6. Inno Setup 6 (veya 7) bulunursa `dist\JustLED-Setup-<sürüm>.exe` derler
   (`-SkipInstaller` ile atlanır). Bulunamazsa nasıl kurulacağını yazar:
   `winget install --id JRSoftware.InnoSetup -e`.

Diğer seçenekler: `-Clean` (PyInstaller önbelleğini temizler).

## Çıktı düzeni

```
dist\JustLED\
  JustLED.exe              # pencereli uygulama (sürüm bilgisi ve simge gömülü)
  _internal\               # Python + PySide6 (yalnızca QtCore/QtGui/QtWidgets)
  openrgb\                 # vendor\openrgb'nin tamamı + VERSIONS.json
    OpenRGB.exe
  THIRD_PARTY_NOTICES.md
dist\JustLED-Setup-<sürüm>.exe
```

`justled.openrgb_runtime`, 6742 portu kapalıysa OpenRGB'yi
`<JustLED.exe klasörü>\openrgb\OpenRGB.exe` yolundan gizli olarak sunucu modunda başlatır.
PyInstaller 6 "datas" öğelerini `_internal\` altına koyduğu için OpenRGB, spec dosyasının
sonundaki adımda doğrudan `dist\JustLED\openrgb\` içine kopyalanır.

Boyut (0.1.0): uygulama ~67 MB + OpenRGB ~49 MB ≈ 116 MB (sıkıştırılmamış). WebEngine, Pdf,
Qml/Quick, Multimedia, 3D vb. Qt modülleri ve `opengl32sw.dll` hariç tutulur.

## Kurulum sihirbazı (packaging\installer.iss)

- Makine geneli kurulum (yönetici gerekir): `C:\Program Files\JustLED`.
- Diller: Türkçe ve İngilizce.
- Başlat menüsü kısayolu; isteğe bağlı masaüstü kısayolu.
- Görevler:
  - **RAM/anakart RGB desteği (PawnIO sürücüsü)** — varsayılan seçili.
    `PawnIO_setup.exe -install -silent` ile sessizce kurulur (başarı kodları 0 ve 3010;
    3010'da yeniden başlatma istenir). Kaldırma bayrağı: `-uninstall -silent`.
  - **OpenRGB'yi arka plan hizmeti olarak çalıştır** — varsayılan seçili. OpenRGB 1.1'in özel
    bir bayrağı yoktur; exe, Hizmet Denetim Yöneticisi tarafından başlatıldığını algılayıp
    6742 portunda başsız sunucu çalıştırır. Kurulum şunu yapar:
    `sc.exe create OpenRGB binPath= "\"{app}\openrgb\OpenRGB.exe\"" start= auto
    DisplayName= "OpenRGB (JustLED)"` ve `sc.exe start OpenRGB`. Böylece JustLED yönetici
    olmadan RAM/anakart RGB'ye erişir. Aynı adlı başka (ör. resmi OpenRGB kurulumundan gelen)
    bir hizmet varsa ona dokunulmaz.
  - **Windows ile başlat** — varsayılan kapalı (HKCU `Run` anahtarı).
- Güncellemede, dosyalar kopyalanmadan önce hizmet ve bu klasörden çalışan JustLED/OpenRGB
  süreçleri durdurulur.
- Kaldırma: hizmet durdurulup silinir, uygulama dosyaları ve `{app}\openrgb\` (hizmetin
  yazdığı `service_config\` dahil) temizlenir. **PawnIO kaldırılmaz** (başka programlar
  kullanabilir); kullanıcı isterse "Uygulamalar" bölümünden ayrıca kaldırabilir.

### Elle derleme

```powershell
& "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe" /DAppVersion=0.1.0 packaging\installer.iss
```

`installer.iss` ve `build.ps1` Türkçe karakter içerdiği için **UTF-8 BOM'lu** kaydedilmelidir
(Inno Setup 6 ve Windows PowerShell 5.1, BOM'suz dosyaları ANSI olarak okur).

## Simge

`packaging\justled.ico` depoya eklenir; yeniden üretmek için:

```powershell
$env:QT_QPA_PLATFORM = 'offscreen'; .venv\Scripts\python.exe packaging\make_icon.py
```

## Lisanslar

`packaging\THIRD_PARTY_NOTICES.md` uygulama klasörüne kopyalanır. OpenRGB GPL-2.0'dır: lisans
metni `openrgb\LICENSE` olarak gelir ve dosyada paketlenen sürümün (1.1, commit `8e16de2`)
kaynak kodu bağlantısı yer alır. **OpenRGB veya PawnIO sürümü değiştirildiğinde
(`scripts\fetch_openrgb.py` / `vendor\VERSIONS.json`) bu dosyadaki sürüm ve bağlantılar da
güncellenmelidir.**

Not: openrgb-python GPL-3.0 lisanslıdır; dağıtılan JustLED ikilisi bu nedenle GPL-3.0 ile
uyumlu bir lisansla yayımlanmalıdır.
