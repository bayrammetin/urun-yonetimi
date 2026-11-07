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
- **Faz:** 3 — Canlı veri akışı ve dashboard (Faz 2 kapandı, ADR-016)
- **Yapıldı:** Faz 1 tamam. Türkçe/İngilizce dil desteği (`i18n.py`, ADR-018), İstasyon sayısı alanı + otomatik 4-6 istasyonlu hat (ADR-019), Çözüm önerisi + uygulama + rastgele arıza + ürün başına süre farkı + uyarı üçgeni/efekt/pencere (`control.py`, ADR-020), 95 test yeşil. Önceki: 75 test yeşil. Faz 3 ilk dilim: `live.py` (LiveSession) + `app.py` (Streamlit), paket `linesim` olarak yeniden adlandırıldı (ADR-017), 71 test yeşil. Faz 2: Reading + Monitor, `slow_down` senaryosu, EWMA kestirimi, projeksiyon, uyarı + öneri, backtest, CLI (`--slow`, `--alerts`, `--backtest N`, `--method montecarlo`, `--min-events`). 65 test yeşil.
- **Sıradaki (yarın):** 1) Açık sorun: simülasyon çalışırken kenar çubuğu açılır listesi açılmıyor, ADR-018'deki seçenekleri dene (en kolayı dili `st.radio` yap). Tarayıcı testi: Playwright headless Chromium, proje dışı venv'de (`python -m venv` + `pip install playwright` + `playwright install chromium`), Claude in Chrome uzantısı bu oturumda bağlanamadı. 2) Sonra iyileştirme (λ̂/μ̂ + projeksiyon çizgisi) ve what-if dilimi. Faz 2 sonucu (ADR-015/016): saf yanlış alarm %2-5, medyan ön uyarı 12-14 dk, kaçırma %17-24 (kabul edilen sınırlama; hızlı ikinci dedektör ertelendi).
- **Not:** Öğrenme projesi: kod yazarken kavramı kısaca açıkla (neden böyle), hazır kütüphaneye kaçmadan önce mantığı göster.
- **Stack (onaylı, 2026-11-05):** Python ≥3.11, kendi DES motoru, uv, pytest, ruff, matplotlib, Streamlit (Faz 3), MIT.
- **Ortam hazır:** uv + venv + smoke test + ruff yeşil. GitHub: https://github.com/bayrammetin/urun-yonetimi (push yapıldı).
- **Komutlar:** `python -m uv run streamlit run src/linesim/app.py` (dashboard) · `python -m uv run pytest` · `python -m uv run ruff check .` · `python -m uv run python -m linesim --means 4 5 8 3 4 --arrival 6 --buffer 5 --plot chart.png` · `... --means 4 5 4 3 4 --arrival 6 --until 2000 --slow C 500 3 --backtest 20`
- **Klasör:** `C:\Users\furka\Desktop\urun-yonetimi` (ASCII yol şart, bkz. ARCHITECTURE.md kurulum notları).
