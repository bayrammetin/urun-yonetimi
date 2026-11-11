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
- **Faz:** 3 neredeyse bitti, Faz 4 (yayın) başladı. Faz 2 kapandı (ADR-016).
- **Yapıldı:** Faz 1-2 (DES motoru, EWMA, projeksiyon, uyarı + öneri, backtest, CLI). Faz 3: Streamlit dashboard, TR/EN (ADR-018), otomatik hat (ADR-019), çözüm önerisi/arıza/renkler (ADR-020), **yavaşlamaya bitiş süresi, istasyon detayı (λ̂/μ̂/ρ + tahmin çizgisi), what-if kaydırıcısı (ADR-021)**. Faz 4: README + ekran görüntüsü, `scenarios/` + `--scenario`, CI iş akışı, CONTRIBUTING. 113 test yeşil, ruff temiz, CI (GitHub Actions) yeşil, commit/push yapıldı. Faz 2 sonucu: saf yanlış alarm %2-5, medyan ön uyarı 12-14 dk, kaçırma %17-24; ardından hızlı ikinci dedektörle (ADR-022) kaçırma %11-16'ya indi. Dil seçicisi açılır liste yerine buton seçici (ADR-022, sorun fragmentten değil baseweb ilk tıklamasındandı).
- **Sıradaki:** 1) README için GIF/demo videosu. 2) Veri girişi arayüzü (CSV/HTTP/MQTT, Faz 3'ten kalan). 3) CI eylem sürümlerini güncelle (Node 20 uyarısı, zararsız). ADR-020 varsayımları "tüm adımları yap" talimatıyla kabul sayıldı; itiraz varsa geri aç. Tarayıcı testi: Playwright headless Chromium, proje dışı venv (scratchpad).
- **Not:** Öğrenme projesi: kod yazarken kavramı kısaca açıkla (neden böyle), hazır kütüphaneye kaçmadan önce mantığı göster.
- **Stack (onaylı, 2026-11-05):** Python ≥3.11, kendi DES motoru, uv, pytest, ruff, matplotlib, Streamlit (Faz 3), MIT.
- **Ortam hazır:** uv + venv + smoke test + ruff yeşil. GitHub: https://github.com/bayrammetin/urun-yonetimi (push yapıldı).
- **Komutlar:** `.\run.bat` (dashboard kısayolu) · `python -m uv run streamlit run src/linesim/app.py` (dashboard) · `python -m uv run pytest` · `python -m uv run ruff check .` · `python -m uv run python -m linesim --means 4 5 8 3 4 --arrival 6 --buffer 5 --plot chart.png` · `... --means 4 5 4 3 4 --arrival 6 --until 2000 --slow C 500 3 --backtest 20`
- **Klasör:** `C:\Users\furka\Desktop\urun-yonetimi` (ASCII yol şart, bkz. ARCHITECTURE.md kurulum notları).
