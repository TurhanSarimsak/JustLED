# JustLED

Bilgisayardaki tüm RGB/LED cihazlarını (anakart, RAM, ekran kartı, fan, klavye, fare, LED şerit…) **tek bir uygulamadan** kontrol etmek için açık kaynak bir masaüstü uygulaması.

> Durum: Geliştiriliyor (Adım 1-8 tamam)

![Cihazlar](docs/img/devices.png)

| Efektler | Masaüstü widget'ı |
|---|---|
| ![Efektler](docs/img/effects.png) | ![Widget](docs/img/widget.png) |

## Nasıl çalışacak?

Her üreticinin cihazı farklı bir protokolle konuşur. JustLED her protokolü sıfırdan yazmak yerine
cihazlara **arka uçlar (backend)** üzerinden ulaşır ve hepsini tek bir ortak arayüzde birleştirir:

```
            ┌──────────────────────────────┐
            │      JustLED Arayüzü (GUI)   │
            └──────────────┬───────────────┘
                           │  Ortak cihaz modeli (Device / Zone / LED / Color)
        ┌──────────────────┼──────────────────────┬─────────────────────┐
        ▼                  ▼                      ▼                     ▼
  OpenRGB SDK      Windows Dynamic Lighting   Razer Chroma SDK    Corsair iCUE SDK
 (anakart, RAM,     (LampArray uyumlu          (Razer cihazlar)   (Corsair cihazlar)
  GPU, fan, çoğu    klavye/fare)
  çevre birimi)
```

| Arka uç | Kapsadığı cihazlar | Not |
|---|---|---|
| **OpenRGB SDK** (TCP, port 6742) | Yüzlerce cihaz: ASUS Aura, MSI Mystic Light, Gigabyte RGB Fusion, RAM, GPU, birçok klavye/fare | Ana arka uç. OpenRGB arka planda sunucu modunda çalışır. |
| **Windows Dynamic Lighting** (LampArray API) | Windows 11 uyumlu HID cihazlar | İşletim sisteminin yerleşik standardı. |
| **Razer Chroma / Corsair iCUE / Logitech** SDK'ları | İlgili markanın cihazları | İsteğe bağlı, sonraki aşamalarda. |
| **Windows Bluetooth pil bilgisi** | Bluetooth kulaklık, fare, klavye, kumanda | Widget'taki şarj göstergesi için. 2.4 GHz alıcılı cihazlar marka protokolleriyle eklenecek. |

## Masaüstü widget'ı

Masaüstünde duran, yarı saydam, sürüklenebilir küçük bir panel:

- Bağlı kablosuz cihazların **şarj yüzdesi** (şarj oluyor / düşük pil uyarısı)
- Her cihazın **anlık LED rengi** ve açık/kapalı durumu
- Tek tıkla hızlı renk / profil değiştirme

## Teknoloji

- **Python 3.12**
- **PySide6 (Qt)** – masaüstü arayüz
- **openrgb-python** – OpenRGB SDK istemcisi
- **winrt (Windows.Devices.Lights)** – Windows Dynamic Lighting

## Yol haritası

- [x] **Adım 1** – Proje iskeleti (paket yapısı, bağımlılıklar, lint/test, koyu tema ve ana pencere kabuğu)
- [x] **Adım 2** – Ortak cihaz modeli + `Backend` arayüzü (renk, LED, **pil seviyesi**)
- [x] **Adım 3** – OpenRGB arka ucu: cihazları listele, tek renk ayarla (komut satırı)
- [x] **Adım 4** – GUI: cihaz kartları + renk seçici
- [x] **Adım 5** – Senkron mod: tüm cihazlara aynı renk / efekt
- [x] **Adım 6** – Efekt motoru (sabit, nefes, gökkuşağı, dalga…)
- [x] **Adım 7** – Pil arka ucu: kablosuz cihazların şarj seviyesi (Windows Bluetooth, sonra marka protokolleri)
- [x] **Adım 8** – **Masaüstü widget'ı**: bağlı cihazların şarjı, LED durumu ve renkleri
- [ ] **Adım 9** – Windows Dynamic Lighting arka ucu
- [ ] **Adım 10** – Profiller (kaydet/yükle), sistem tepsisi, Windows ile başlat
- [ ] **Adım 11** – Marka SDK'ları (Razer, Corsair, Logitech)
- [~] **Adım 12** – Paketleme (tek .exe / installer) ve sürüm

## Gereksinimler (kullanım için)

1. [OpenRGB](https://openrgb.org) kurulu olmalı ve **SDK Server** açık olmalı (`OpenRGB.exe --server`).
2. Aynı cihazı kontrol eden üretici yazılımları (Armoury Crate, iCUE, Mystic Light…) kapatılmalı;
   aksi halde cihaz üzerinde çakışma olur.

## Geliştirme

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e ".[dev]"

.\.venv\Scripts\python.exe -m justled          # uygulamayı çalıştır
.\.venv\Scripts\python.exe -m justled --demo   # donanımsız demo
.\.venv\Scripts\python.exe -m pytest    # testler
.\.venv\Scripts\ruff.exe check .        # lint
.\.venv\Scripts\python.exe -m justled.cli list           # OpenRGB cihazlarını listele
.\.venv\Scripts\python.exe -m justled.cli set all "#ff0000" # hepsini kırmızı yap
.\.venv\Scripts\python.exe -m justled.cli --mock list    # donanımsız demo
```

## Lisans

Belirlenecek (OpenRGB GPL-2.0 olduğundan, onun kodunu içermeden SDK üzerinden konuştuğumuz için serbestçe seçilebilir).
