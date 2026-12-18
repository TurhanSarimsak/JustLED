# JustLED

Bilgisayardaki tüm RGB/LED cihazlarını (anakart, RAM, ekran kartı, fan, klavye, fare, LED şerit…) **tek bir uygulamadan** kontrol etmek için açık kaynak bir masaüstü uygulaması.

> Durum: Planlama aşaması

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

## Teknoloji

- **Python 3.12**
- **PySide6 (Qt)** – masaüstü arayüz
- **openrgb-python** – OpenRGB SDK istemcisi
- **winrt (Windows.Devices.Lights)** – Windows Dynamic Lighting

## Yol haritası

- [ ] **Adım 1** – Proje iskeleti (paket yapısı, bağımlılıklar, lint/test)
- [ ] **Adım 2** – Ortak cihaz modeli + `Backend` arayüzü
- [ ] **Adım 3** – OpenRGB arka ucu: cihazları listele, tek renk ayarla (komut satırı)
- [ ] **Adım 4** – Basit GUI: cihaz listesi + renk seçici
- [ ] **Adım 5** – Senkron mod: tüm cihazlara aynı renk / efekt
- [ ] **Adım 6** – Efekt motoru (sabit, nefes, gökkuşağı, dalga…)
- [ ] **Adım 7** – Windows Dynamic Lighting arka ucu
- [ ] **Adım 8** – Profiller (kaydet/yükle), sistem tepsisi, Windows ile başlat
- [ ] **Adım 9** – Marka SDK'ları (Razer, Corsair, Logitech)
- [ ] **Adım 10** – Paketleme (tek .exe / installer) ve sürüm

## Gereksinimler (kullanım için)

1. [OpenRGB](https://openrgb.org) kurulu olmalı ve **SDK Server** açık olmalı (`OpenRGB.exe --server`).
2. Aynı cihazı kontrol eden üretici yazılımları (Armoury Crate, iCUE, Mystic Light…) kapatılmalı;
   aksi halde cihaz üzerinde çakışma olur.

## Lisans

Belirlenecek (OpenRGB GPL-2.0 olduğundan, onun kodunu içermeden SDK üzerinden konuştuğumuz için serbestçe seçilebilir).
