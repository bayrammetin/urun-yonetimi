# ARCHITECTURE

> Durum: **taslak**. Tech stack henüz seçilmedi; bu belge kararlar alındıkça güncellenir.

## 1. Problem Tanımı
Seri bir hatta istasyonlar `S1 → S2 → ... → Sn` sırasıyla dizilir. Her istasyonun önünde (sonlu veya sonsuz) bir tampon vardır. İstasyon hızları zamanla değişir (operatör yorgunluğu, arıza, ayar değişikliği). Sistem:
1. Anlık hızları alır,
2. Tamponların yakın gelecekte nasıl dolacağını projekte eder,
3. Eşik aşılacaksa uyarı ve aksiyon önerisi üretir.

## 2. Mantıksal Mimari

```
 Veri Kaynağı ──► Ingest ──► Durum Deposu ──► Tahmin Motoru ──► Uyarı/Öneri ──► Dashboard
 (sensör/sim)    (doğrula)   (anlık+geçmiş)   (projeksiyon)     (kurallar)       (canlı UI)
                                   ▲
                                   └── Simülatör (aynı model: test verisi + what-if)
```

Bileşenler:
- **Domain Çekirdeği:** Station, Buffer, Line, hız/servis süresi modelleri. Saf mantık, IO yok.
- **Simülatör:** Çekirdeği zamanda ilerletir. İki rol: (a) sentetik veri üretimi, (b) what-if ve backtest.
- **Ingest:** Dış kaynaktan olay/ölçüm alır (başta sentetik, sonra CSV/MQTT/HTTP).
- **Durum Deposu:** Anlık durum + kısa geçmiş (kayan pencere). Başta bellek içi.
- **Tahmin Motoru:** λ, μ kestirimi ve ileri projeksiyon (bkz. §3).
- **Uyarı/Öneri Motoru:** Kural tabanlı; tahmini çıktıyı aksiyona çevirir.
- **API + Dashboard:** Durum ve uyarıları gerçek zamanlı gösterir.

Temel ilke: **Domain çekirdeği hiçbir şeye bağımlı değildir.** Simülatör, tahmin ve arayüz çekirdeğe bağımlıdır.

## 3. Matematiksel / Algoritmik Model
Başlangıç için basit ve açıklanabilir yöntemler; karmaşıklık ancak gerekirse eklenir.

**Akış dengesi (fluid / deterministik yaklaşım):**
- Tampon değişimi: `dQ/dt = λ_i(t) − μ_i(t)`, `λ_i = μ_{i-1}` (önceki istasyonun çıkışı, starvation/blocking hariç)
- Kapasiteye kalan süre: `t_dolma = (K_i − Q_i) / (λ_i − μ_i)` (λ > μ ise)
- Uyarı koşulu: `t_dolma ≤ horizon` (örn. 30 dk)

**Hız kestirimi:** EWMA veya kayan pencere ortalaması. Trend için basit doğrusal eğim.

**Belirsizlik:** Servis süreleri rastgele olduğundan tek bir sayı yerine aralık/olasılık verilebilir (Monte Carlo ile N simülasyon, "30 dk içinde taşma olasılığı %X"). Bu, Faz 2'nin ikinci aşamasıdır.

**Doğrulama:** Bilinen kuyruk teorisi sonuçları (M/M/1: ρ, ortalama kuyruk) ile simülatör testi. Tahmin motoru backtest ile ölçülür: öngörülen vs. gerçekleşen yığılma zamanı.

**Simülasyon yaklaşımı (karar gerekli):**
- *Discrete-event (olay tabanlı):* doğru, verimli, kuyruk sistemleri için standart.
- *Zaman adımlı:* basit, canlı akışa ve görselleştirmeye daha yakın.

## 4. Veri Modeli (taslak)
```
Station:  id, name, service_rate (ürün/dk), rate_dist, operators, status
Buffer:   station_id, capacity, level
Line:     ordered stations, buffers
Reading:  station_id, timestamp, rate_in, rate_out, buffer_level
Alert:    station_id, predicted_at, eta_minutes, severity, suggestion
```

## 5. Kalite Hedefleri
- **Açıklanabilirlik:** Her uyarının nedeni gösterilebilmeli (formül, girdiler). Fabrika kullanıcısı kara kutuya güvenmez.
- **Tekrarlanabilirlik:** Seed'li simülasyon.
- **Genişletilebilirlik:** Yeni dağılım, yeni kural, yeni veri kaynağı eklemek çekirdeği değiştirmemeli.
- **Basitlik:** MVP için tek süreç, bellek içi durum; ölçeklenme sonraya.

## 6. Açık Kararlar (birlikte verilecek)
| # | Karar | Seçenekler | Not |
|---|---|---|---|
| D1 | Ana dil / stack | Python (hızlı prototip, SimPy, bilimsel kütüphane) · TypeScript (tek dil, canlı UI kolay) · Python backend + React/TS frontend | Faz 1'i etkiler |
| D2 | Simülasyon motoru | Kendi motorumuz · SimPy · zaman adımlı | Öğrenme/kontrol vs. hız |
| D3 | Veri kaynağı | Yalnızca sentetik · CSV replay · MQTT/OPC UA | MVP için sentetik önerilir |
| D4 | Arayüz | CLI · Streamlit/Dash · web (React) | Faz 3 |
| D5 | Gerçek zamanlı iletim | WebSocket · SSE · polling | Faz 3 |
| D6 | Kalıcılık | Bellek içi · SQLite · zaman serisi DB | MVP'de bellek içi |
| D7 | Hat topolojisi | Yalnızca seri · paralel/dallanma | MVP seri |
| D8 | Tahmin yöntemi | Deterministik akış dengesi · Monte Carlo · ML | Önce deterministik |
| D9 | Lisans | MIT · Apache-2.0 | Açık kaynak |

## 7. Alınan Kararlar (ADR günlüğü)
Her karar için: tarih, karar, gerekçe, reddedilen alternatifler.

**Kesinleşen (2026-11-05)**
- **Proje türü:** Öğrenme projesi. Anlaşılırlık ve öğretici olmak, üretim ölçeğinden önemli.
- **D7 Topoloji:** Yalnızca seri hat. Paralel/dallanma kapsam dışı.

**Öneri — kullanıcı onayı bekleniyor (revize edilebilir)**
| Karar | Öneri | Gerekçe |
|---|---|---|
| D1 Dil | **Python 3.12+** | Simülasyon, istatistik ve veri için en rahat ekosistem; öğrenme için okunaklı |
| D2 Motor | **Kendi discrete-event motorumuz** (`heapq` + saat). SimPy sadece sonradan çapraz doğrulama için | Kuyruk simülasyonunun mantığını öğretir, bağımlılık yok, tam kontrol |
| D3 Veri | **Sentetik** (simülatör üretir); sonra CSV replay | Gerçek veriye bağımlılık yok, senaryolar kontrol edilebilir |
| D4 Arayüz | Faz 1-2: **CLI + matplotlib**. Faz 3: **Streamlit** dashboard | Hızlı sonuç; React öğrenme yükü proje odağını kaydırır |
| D5 Canlı akış | Streamlit'in kendi yenilemesi; gerekirse FastAPI + SSE | Önce basit, ihtiyaç doğarsa ayır |
| D6 Kalıcılık | Bellek içi; gerekirse SQLite | MVP'de gereksiz |
| D8 Tahmin | Önce **deterministik akış dengesi** (EWMA hız + `t_dolma`), sonra **Monte Carlo** | Açıklanabilir; ML sonraya |
| D9 Lisans | MIT | Basit, yaygın |

**Kurulum notları (2026-11-05):**
- Makinede Python 3.11.9 var, bu yüzden hedef **Python ≥3.11** (3.12 şart değil). `uv` pip ile kuruldu: komutlar `python -m uv ...`.
- Proje klasörü başta `Ürün yönetim` idi. `uv`'nin editable `.pth` dosyası UTF-8, Python 3.11 Windows'ta bunu sistem kod sayfasıyla okuyor ve paket import edilemiyordu. Çözüm: klasör ASCII adlı `urun-yonetimi`'ne taşındı. **Yola ASCII olmayan karakter koyma.**
- Çalıştırma: `python -m uv run pytest` · `python -m uv run ruff check .`

**Araçlar:** `uv` (ortam/bağımlılık) · `pytest` (test) · `ruff` (lint+format) · `numpy` (dağılımlar, gerekirse) · `matplotlib` · type hints + `dataclasses`. GitHub Actions ile CI (Faz 4).

**Önerilen klasör yapısı**
```
src/bottleneck/
  domain/      # Station, Buffer, Line (saf mantık)
  sim/         # olay motoru, dağılımlar
  forecast/    # hız kestirimi, projeksiyon, uyarı kuralları
  cli.py
  app.py       # Streamlit (Faz 3)
tests/
scenarios/     # örnek hat konfigürasyonları (YAML/JSON)
docs/
```
