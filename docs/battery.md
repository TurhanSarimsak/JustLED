# Pil seviyesi okuma (winbattery)

`justled.backends.windows_battery.WindowsBatteryBackend` (`name = "winbattery"`), eşleştirilmiş
Bluetooth cihazlarının pil seviyesini gösterir. Bu cihazlarda LED yoktur (`zones=[]`,
`set_zone_colors` → `BackendError("Bu cihazda LED yok")`).

## Desteklenen kaynaklar

- **PnP cihaz özelliği `DEVPKEY_Bluetooth_Battery`**
  (`{104EA319-6EE2-4701-BD47-8DDBF425BBE5} 2`, BYTE 0–100). Windows'un Ayarlar > Bluetooth
  sayfasında gösterdiği değerle aynıdır.
  - Bluetooth Classic: Hands-Free/HFP pil bildirimi yapan kulaklıklar.
  - Bluetooth LE: GATT Battery Service (0x180F) sunan fare, klavye, kulaklık vb.
- Okuma, **SetupAPI + CfgMgr32 üzerinden ctypes** ile yapılır: yönetici izni, PowerShell
  süreci veya ek paket gerekmez; tüm cihaz ağacı ~25 ms'de taranır
  (`Get-PnpDeviceProperty` ile aynı iş ~40 sn sürüyordu).
- Aynı fiziksel cihazın düğümleri `ContainerId` ile tek kayda indirgenir; ad, kök düğümden
  (`BTHENUM\DEV_…` / `BTHLE\DEV_…`) alınır.
- Tür tahmini sırası: Class of Device → LE Appearance → cihaz adı → alt düğümlerin Windows sınıf
  GUID'i (Mouse/Keyboard/XnaComposite/Media) → alt düğüm adları → `other`.
- Bağlantı durumu: `{83DA6326-97A6-4088-9453-A1923F573B29} 15` (bağlı mı) özelliği; yoksa düğümün
  başlatılmış (`DN_STARTED`) olup olmadığına bakılır.
- OS erişimi enjekte edilebilir bir sağlayıcının (`BatteryProvider`) arkasındadır; testler sahte
  kayıtlarla her platformda çalışır.

## Sınırlamalar

- Şarj oluyor/doluyor bilgisi Windows tarafından verilmez → durum `unknown`.
- Değer, Windows'un en son okuduğu değerdir; bağlı olmayan cihazlarda eski olabilir.
- 2.4 GHz alıcılı (dongle) cihazlar (Logitech Lightspeed/Unifying, Razer HyperSpeed, Corsair
  Slipstream, SteelSeries vb.) bu yolla görünmez; üretici protokolü gerekir.
- Class of Device anahtarı ve "bağlı" özelliği gerçek bir eşleştirilmiş cihazla bu makinede
  doğrulanamadı (test anında eşleştirilmiş cihaz yoktu).
- LE Appearance değeri şu an PnP'den okunmuyor (alan hazır, sağlayıcı doldurmuyor).

## Gelecek: üretici protokolleri

- **Logitech HID++ 2.0**: `UNIFIED_BATTERY` (0x1004) / `BATTERY_STATUS` (0x1000) özellikleri;
  alıcı üzerinden de çalışır, şarj durumunu da verir (bkz. Solaar, libratbag).
- **Razer**: USB HID feature report ile pil (0x07/0x80) ve şarj (0x07/0x84) sorguları
  (bkz. OpenRazer).
- **Corsair**: iCUE SDK veya HID protokolü (bkz. ckb-next, OpenLinkHub).
- **SteelSeries / HyperX kulaklıklar**: HID çıkış/girdi raporları (bkz. HeadsetControl).
- İsteğe bağlı: WinRT `Windows.Devices.Enumeration` ile LE Appearance ve anlık bağlantı durumu.
