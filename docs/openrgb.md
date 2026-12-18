# Gömülü OpenRGB

JustLED, RGB donanımını OpenRGB'nin SDK sunucusu (varsayılan `127.0.0.1:6742`) üzerinden
yönetir. Son kullanıcı OpenRGB'yi **ayrıca kurmaz**: OpenRGB JustLED ile birlikte gelir ve
JustLED onu kendisi başlatıp kapatır.

## Sabitlenen sürümler

| Bileşen | Sürüm | Kaynak | SHA-256 |
|---|---|---|---|
| OpenRGB Windows 64-bit | 1.1 (16.10.2026) | `https://codeberg.org/OpenRGB/OpenRGB/releases/download/release_1.1/OpenRGB_1.1_Windows_64_8e16de2.zip` | `63291726c6fc84eb479ef2ee752e97e1187f6ce9c49fd27eee40ded588a8172a` |
| OpenRGB LICENSE (GPL-2.0) | release_1.1 | `https://codeberg.org/OpenRGB/OpenRGB/raw/tag/release_1.1/LICENSE` | `7687b2f71c25336b0273f5c175286ebbc12d89add925b2f6c333e51fa3b1782d` |
| PawnIO kurulum aracı | 2.2.0 | `https://github.com/namazso/PawnIO.Setup/releases/download/2.2.0/PawnIO_setup.exe` | `1f519a22e47187f70a1379a48ca604981c4fcf694f4e65b734aaa74a9fba3032` |

Kaynaklar: <https://openrgb.org/releases.html>, <https://pawnio.eu>. Resmi zip bir LICENSE
dosyası içermediği için GPL metni aynı etiketten ayrıca indirilir.

## İndirme

```powershell
.venv\Scripts\python.exe scripts\fetch_openrgb.py          # eksikse indir
.venv\Scripts\python.exe scripts\fetch_openrgb.py --force  # yeniden indir
```

Betik yalnızca standart kütüphaneyi kullanır, her dosyanın SHA-256 özetini doğrular ve
tekrar çalıştırıldığında hiçbir şey indirmez. Sürüm yükseltmek için betikteki URL ve özetleri
güncelleyin.

Klasör düzeni (`vendor/` git'e girmez):

```
vendor/
  VERSIONS.json            {"openrgb": {version,url,sha256}, "pawnio": {...}}
  openrgb/OpenRGB.exe      + Qt6 DLL'leri, *.bin SMBus modülleri, LICENSE
  pawnio/PawnIO_setup.exe
```

Paketlenmiş (PyInstaller onedir) uygulamada beklenen yol:
`<JustLED.exe klasörü>\openrgb\OpenRGB.exe`.

## OpenRGB komut satırı (1.1)

`OpenRGB.exe` bir GUI uygulamasıdır; `--help` çıktısı yalnızca bir konsoldan
(`AttachConsole`) çalıştırıldığında görünür, yönlendirilmiş çıktıya yazılmaz. Aşağıdaki liste
`cli.cpp` ve `startup/main_Windows.cpp` (etiket `release_1.1`) kaynaklarından alınmıştır.

| Bayrak | Anlamı |
|---|---|
| `--server` | SDK sunucusunu başlatır. `--gui` verilmezse **GUI açılmaz** (headless); işlem sunucu kapanana kadar çalışır. |
| `--server-host <ip>` | Sunucu adresi (varsayılan `127.0.0.1`). |
| `--server-port <port>` | Sunucu portu (varsayılan `6742`, 1024–65535). |
| `--gui` | GUI'yi gösterir (hiç parametre verilmezse de GUI açılır). |
| `--startminimized` | GUI'yi sistem tepsisinde simge durumunda başlatır (`--gui` içerir). |
| `--noautoconnect` | Açılışta yerel bir sunucuya istemci olarak bağlanmayı denemez. |
| `--nodetect` | Açılışta donanım taraması yapmaz. |
| `--localconfig` / `--config <yol>` | Yapılandırma klasörünü değiştirir (varsayılan `%APPDATA%\OpenRGB`). |
| `--loglevel <0-6>`, `-v`, `-vv` | Günlük ayrıntısı. |
| `--autostart-enable <argümanlar>` / `--autostart-disable` / `--autostart-check` | Oturum açılışında OpenRGB'yi başlatma kaydı. |
| `-l`, `-d`, `-z`, `-c`, `-m`, `-b`, `-p` … | Tek seferlik CLI renk/mod/profil komutları. |

JustLED'in kullandığı komut:

```
OpenRGB.exe --server --noautoconnect --server-port 6742
```

Çalışma klasörü `OpenRGB.exe`'nin klasörüdür, işlem `CREATE_NO_WINDOW` ile pencere
olmadan başlatılır. Sunucu portu ~1 sn içinde açılır; donanım taraması arka planda birkaç
saniye daha sürer (cihazlar sonradan listeye eklenir).

### Windows hizmeti (1.1'de var)

OpenRGB 1.x Windows'ta **hizmet olarak** çalışabilir; ayrı bir `--service` bayrağı yoktur.
`OpenRGB.exe`, hizmet denetim yöneticisi (SCM) tarafından başlatıldığını kendisi algılar
(`StartServiceCtrlDispatcher`, hizmet adı `OpenRGB`). Hizmet olarak başlatıldığında:

- Komut satırı argümanları **yok sayılır**; her zaman headless sunucu + `--noautoconnect`
  davranışı uygulanır, port varsayılan `6742`'dir.
- Yapılandırma klasörü `<OpenRGB.exe klasörü>\service_config` olur (otomatik oluşturulur;
  kurulum klasörü yazılabilir olmalı veya hizmet LocalSystem olarak çalışmalı).
- LocalSystem hesabıyla çalıştığı için RAM/anakart RGB'sine (PawnIO ile) erişebilir.

Kurulum (yönetici olarak, Inno Setup `[Run]` bölümünde de kullanılabilir):

```bat
sc.exe create OpenRGB binPath= "\"C:\Program Files\JustLED\openrgb\OpenRGB.exe\"" start= auto DisplayName= "OpenRGB SDK Server (JustLED)"
sc.exe start OpenRGB
```

Kaldırma: `sc.exe stop OpenRGB` ve `sc.exe delete OpenRGB`.

## Yönetici hakları ve PawnIO

RAM ve bazı anakartların RGB'si SMBus erişimi ister: bunun için **PawnIO sürücüsü kurulu**
olmalı ve OpenRGB **yönetici olarak** çalışmalıdır. PawnIO sessiz kurulum:
`PawnIO_setup.exe -install -silent` (yönetici gerekir).

JustLED'i normal kullanıcı olarak açtığınızda başlattığı OpenRGB de yönetici olmadan çalışır:
USB/HID cihazları (ekran kartı, fare, kulaklık…) görünür, RAM/anakart görünmeyebilir.
`RuntimeStatus.needs_elevation_hint` bu durumda `True` olur ve arayüz kullanıcıyı
bilgilendirebilir; JustLED kendiliğinden UAC istemi açmaz. Kalıcı çözüm: kurulumda
yukarıdaki hizmeti oluşturmak — JustLED portu açık bulunca hizmeti kullanır.

## JustLED'deki davranış (`justled.openrgb_runtime`)

1. Port açıksa (hizmet ya da kullanıcının kendi OpenRGB'si çalışıyorsa) hiçbir şey yapılmaz
   (`ALREADY_RUNNING`).
2. Değilse `OpenRGB.exe` şu sırayla aranır: paketlenmiş `openrgb\` klasörü → depo
   `vendor\openrgb\` → `Program Files\OpenRGB` → `%LOCALAPPDATA%\Programs\OpenRGB`.
   Bulunamazsa `NOT_FOUND`.
3. Bulunursa gizli başlatılır ve port 10 sn'ye kadar yoklanır (`STARTED` / `FAILED`).
   Bu iş arka plan iş parçacığında yapılır; arayüz donmaz. Başarılı olunca
   `DeviceService.reconnect()` hemen ve tarama bitsin diye 8 sn sonra bir kez daha çağrılır.
4. Uygulama kapanırken yalnızca JustLED'in **kendi başlattığı** OpenRGB sonlandırılır
   (terminate, 3 sn sonra kill). Hizmete veya kullanıcının OpenRGB'sine dokunulmaz.

Otomatik başlatmayı kapatmak: `justled --no-openrgb-autostart`. `--demo` modunda ve
uzak bir `--openrgb-host` verildiğinde de OpenRGB başlatılmaz.
