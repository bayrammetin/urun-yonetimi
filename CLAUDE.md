# CLAUDE.md — Proje Hafızası

## Proje
**Dinamik Darboğaz (Bottleneck) ve Kuyruk Simülatörü**

Fabrika üretim hattında her istasyonun (makine/operatör) işlem süresi farklıdır. Hızlı istasyondan çıkan ürünler yavaş istasyonun önünde birikir. Bu proje anlık bant/istasyon hızlarını izler, kuyruk dinamiğini simüle eder ve **proaktif uyarı** üretir:
> "30 dk sonra C istasyonunda yığılma olacak; bandı yavaşlatın veya oraya operatör kaydırın."

Ana değer: sorun olduktan sonra raporlamak değil, **olmadan önce tahmin etmek**.

## Çalışma Düzeni
- Kullanıcı projenin **mühendisi ve karar vericisidir**. Mimari ve tech stack kararları birlikte alınır. Claude tek taraflı büyük karar vermez; seçenekleri ve bir öneriyi sunar.
- Claude gereken yerde yardım eder, yönlendirir, kod yazar, gerekçe açıklar.
- Proje sonunda GitHub'a açık kaynak olarak yüklenecek: README, kurulum ve demo kalitesi önemli.
- Konuşma dili: **Türkçe**. Kod, değişken adları, commit mesajları: **İngilizce**.

## Hafıza Dosyaları
| Dosya | Amaç |
|---|---|
| `CLAUDE.md` | Bu dosya: bağlam, kurallar, güncel durum |
| `ROADMAP.md` | Fazlar, görevler, ilerleme |
| `ARCHITECTURE.md` | Sistem tasarımı, matematiksel model, ADR günlüğü (kabul edilen + onay bekleyen) |

Her önemli karardan veya fazdan sonra bu dosyalar güncellenir.

## Kod Kuralları (tech stack netleşince genişletilecek)
- Önce çalışan en küçük dilim (vertical slice), sonra genişletme.
- Simülasyon çekirdeği (domain) arayüzden/IO'dan bağımsız ve test edilebilir olmalı.
- Simülasyon deterministik olmalı: rastgelelik seed'li (tekrarlanabilir testler).
- Her tahmin/uyarı mantığı için birim test.
- Gereksiz soyutlama ve erken optimizasyon yok.

## Alan Sözlüğü
- **İstasyon (Station):** Bant üzerindeki bir işlem noktası (makine veya operatör).
- **Servis süresi / hız:** İstasyonun bir ürünü işleme süresi / saniyedeki ürün sayısı (μ).
- **Varış hızı (λ):** İstasyona gelen ürün hızı (genelde önceki istasyonun çıkış hızı).
- **Kuyruk / tampon (Buffer):** İstasyon önünde bekleyen ürünler; kapasitesi sınırlı olabilir.
- **Darboğaz:** Kapasitesi en düşük, kuyruğu büyüyen istasyon (λ ≥ μ).
- **Kullanım oranı (ρ = λ/μ):** ρ ≥ 1 ise kuyruk sınırsız büyür.
- **Starvation / Blocking:** İstasyonun girdi beklemesi / çıktısının dolu tampon yüzünden durması.
- **Horizon:** Tahminin bakacağı ileri zaman penceresi (örn. 30 dk).

## Güncel Durum
- **Faz:** 1 tamam → Faz 2 — Proaktif tahmin ve uyarı (tasarım kabul edildi, koda başlamak için kullanıcı onayı bekleniyor)
- **Yapıldı:** Hafıza dosyaları, stack; DES motoru, Station/Buffer/Line, blocking, M/M/1 doğrulaması, metrikler (kullanım, bloke, kuyruk, bekleme), darboğaz tespiti, CLI + grafik.
- **Sıradaki:** Kullanıcı "başla" deyince Faz 2: önce `Reading` + `Monitor`, sonra hız değişim senaryosu, EWMA kestirimi, projeksiyon, uyarı, backtest. ADR-008..011 kabul edildi (EWMA α=0.2, %90 / 20 ürün eşiği, 1 birim = 1 dk). **Onay gelmeden Faz 2 kodu yazma.**
- **Not:** Öğrenme projesi: kod yazarken kavramı kısaca açıkla (neden böyle), hazır kütüphaneye kaçmadan önce mantığı göster.
- **Stack (onaylı, 2026-11-05):** Python ≥3.11, kendi DES motoru, uv, pytest, ruff, matplotlib, Streamlit (Faz 3), MIT.
- **Ortam hazır:** uv + venv + smoke test + ruff yeşil. GitHub: https://github.com/bayrammetin/urun-yonetimi (push yapıldı).
- **Komutlar:** `python -m uv run pytest` · `python -m uv run ruff check .` · `python -m uv run python -m bottleneck --means 4 5 8 3 4 --arrival 6 --buffer 5 --plot chart.png`
- **Klasör:** `C:\Users\furka\Desktop\urun-yonetimi` (ASCII yol şart, bkz. ARCHITECTURE.md kurulum notları).
