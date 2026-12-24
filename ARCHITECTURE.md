# ARCHITECTURE

> Durum: **Faz 1-3 tamam, Faz 4 (yayın) son adımda.** Proje saf simülasyondur, gerçek veri bağlantısı kapsam dışı (ADR-023). Tahmin hattı: Reading → EWMA kestirim → projeksiyon → uyarı/öneri, backtest'le ölçüldü (ADR-012..015, 022).

## 1. Problem Tanımı
Seri bir hatta istasyonlar `S1 → S2 → ... → Sn` sırasıyla dizilir. Her istasyonun önünde (sonlu veya sonsuz) bir tampon vardır. İstasyon hızları zamanla değişir (operatör yorgunluğu, arıza, ayar değişikliği). Sistem:
1. Anlık hızları alır,
2. Tamponların yakın gelecekte nasıl dolacağını projekte eder,
3. Eşik aşılacaksa uyarı ve aksiyon önerisi üretir.

## 2. Mantıksal Mimari

```
 Simülatör ──► Monitor ──► Tahmin Motoru ──► Uyarı/Öneri ──► Dashboard / CLI
 (olay motoru)  (Reading)   (projeksiyon)     (kurallar)       (LiveSession)
     ▲                                             │
     └──────────── Controller (çözümü uygula) ◄────┘
```

Bileşenler:
- **Domain Çekirdeği:** Item, Buffer (+ Faz 2'de Reading). Saf mantık, IO yok.
- **Simülatör:** Olay motoru + Station + Line. İki rol: (a) sentetik veri üretimi, (b) what-if ve backtest.
- **Monitor:** Simülasyondan periyodik `Reading` üretir; tahmin motorunun tek girdisi.
- **LiveSession:** Anlık durum + ölçüm geçmişi, bellek içi.
- **Tahmin Motoru:** λ, μ kestirimi ve ileri projeksiyon (bkz. §3).
- **Uyarı/Öneri Motoru:** Kural tabanlı; tahmini çıktıyı aksiyona çevirir.
- **Controller:** Çözüm önerir, uygular, geri alır; rastgele arıza üretir (ADR-020).
- **Dashboard:** Durum ve uyarıları gösterir (Streamlit).

Temel ilke: **Tahmin motoru simülatörü tanımaz.** Sadece `Reading` akışı görür; böylece gerçek hızlara bakıp kopya çekemez, onları kestirmek zorundadır.

## 3. Matematiksel / Algoritmik Model

**Simülasyon (uygulandı, Faz 1):** Ayrık olay motoru. Saat bir olaydan diğerine atlar; olaylar `(zaman, sıra no)` anahtarlı min-heap'te tutulur. Aynı zamanlı olaylarda sıra no belirleyicidir (determinizm).

**Blocking semantiği (uygulandı):** *Hizmet sonrası bloke* (blocking-after-service). İşi biten istasyon, sonraki istasyon dolu (meşgul **ve** tamponu dolu) ise ürünü elinde tutar ve yeni iş almaz; sonraki istasyon yer açınca bloke olanı serbest bırakır. İlk istasyon doluysa gelen ürün reddedilir (`rejected`).

**Metrikler (uygulandı):** Zaman integralleri geçen süreye bölünür.
- Kullanım `util` = yalnızca gerçek işleme süresi / toplam süre. Bloke süre `blocked` ayrı tutulur.
- Ort. kuyruk = `∫ Q dt / T`; ort. bekleme = toplam bekleme / servise giren ürün. Little yasası `L = λW` testle doğrulandı.

**Akış dengesi (fluid) tahmini (Faz 2, ADR-008..011):**
- Tampon değişimi: `dQ/dt = λ_i − μ_i`
- Eşiğe kalan süre: `t_eşik = (θ_i − Q_i) / (λ_i − μ_i)` (λ > μ ise), `θ_i` uyarı seviyesi
- Uyarı koşulu: `t_eşik ≤ horizon`
- **μ kapasitedir, throughput değil.** Kararlı hatta çıkış hızı = giriş hızı olur; bu μ'yu değil λ'yı gösterir. Doğru kestirim: `μ̂ = tamamlanan / işleme (busy) süresi`.
- Belirsizlik: Servis süreleri rastgele olduğundan ρ<1 iken bile kuyruk dalgalanır. Deterministik model bunu görmez; olasılıksal ikinci aşama Monte Carlo (ADR-011).

**Doğrulama:** M/M/1 teorisi (uygulandı). Tahmin motoru backtest ile ölçülecek: öngörülen vs. gerçekleşen yığılma zamanı, yanlış alarm oranı.

## 4. Veri Modeli
Uygulanan:
```
Item:     id, created_at
Buffer:   capacity (None=sınırsız), FIFO
Station:  name, service_time (örnekleyici), buffer, downstream/upstream, busy, blocked_item,
          metrikler: busy_time, blocked_time, queue_area, wait_total, started, completed
Line:     seri istasyonlar, buffer_capacity, exited, rejected
StationStats: name, utilization, blocked, avg_queue, avg_wait, completed, throughput
```
Faz 2 (taslak):
```
Reading:  station, t, window, queue_len, arrivals, completions, busy_time, blocked_time
Estimate: station, t, lambda_hat, mu_hat, queue_len
Alert:    station, t_raised, eta, severity, suggestion
```

## 5. Kalite Hedefleri
- **Açıklanabilirlik:** Her uyarının nedeni gösterilebilmeli (formül, girdiler). Fabrika kullanıcısı kara kutuya güvenmez.
- **Tekrarlanabilirlik:** Seed'li simülasyon (global `random` yok, açık `Random` örneği).
- **Genişletilebilirlik:** Yeni dağılım, yeni kural, yeni veri kaynağı eklemek çekirdeği değiştirmemeli.
- **Basitlik:** MVP için tek süreç, bellek içi durum.

## 6. Karar Durumu
| # | Karar | Durum |
|---|---|---|
| D1 | Dil/stack | ✅ ADR-001 |
| D2 | Simülasyon motoru | ✅ ADR-002 |
| D3 | Veri kaynağı | ✅ ADR-003, ADR-023 (yalnızca simülasyon) |
| D4 | Arayüz | ✅ ADR-004 (CLI+matplotlib → Streamlit) |
| D5 | Gerçek zamanlı iletim | ✅ ADR-017 (Streamlit içinde adım adım) |
| D6 | Kalıcılık | ✅ ADR-005 (bellek içi) |
| D7 | Topoloji | ✅ ADR-006 (seri) |
| D8 | Tahmin yöntemi | ✅ ADR-008..011 (2026-11-05) |
| D9 | Lisans | ✅ MIT |

## 7. ADR Günlüğü

### Kabul edilenler
**ADR-001 — Python ≥3.11, uv, pytest, ruff (2026-11-05).** Simülasyon/istatistik ekosistemi, okunaklılık. Makinede 3.11.9 var, 3.12 şart değil. Reddedilen: TypeScript (tek dil avantajı, ama ekosistem zayıf), Python+React (öğrenme yükü).

**ADR-002 — Kendi discrete-event motoru (2026-11-05).** `heapq` + saat. Kuyruk mantığını öğretir, bağımlılık yok, tam kontrol. Reddedilen: SimPy (sonra çapraz doğrulama için olabilir), zaman adımlı (çoğu adım boşa, hassasiyet/hız ödünleşimi).

**ADR-003 — Sentetik veri (2026-11-05).** "Sentetik" = simülatörün seed'li rastgelelikle ürettiği veri. Sonra CSV replay. Tahmin kodu veri kaynağını bilmez (§2).

**ADR-004 — Arayüz (2026-11-05).** Faz 1-2 CLI + matplotlib, Faz 3 Streamlit. Reddedilen: React.

**ADR-005 — Kalıcılık yok (2026-11-05).** Bellek içi; gerekirse SQLite.

**ADR-006 — Yalnızca seri hat (2026-11-05).** Paralel/dallanma kapsam dışı.

**ADR-007 — Darboğaz = en yüksek kullanım (2026-11-05).** İlk sürüm "en büyük ortalama kuyruk" idi. Sınırlı tamponda yanlış istasyonu seçti (C yerine B): kuyruk kapasiteyle kırpılıyor ve darboğazın önündeki istasyonlar sırf bloke oldukları için dolu görünüyor. Kullanım yalnızca gerçek işleme süresini saydığından bloke/aç kalan istasyonlar yanıltmıyor; eşitlikte kuyruk belirleyici. Regresyon testi var. Ders: Faz 2 kuyruk uzunluğuna tek başına güvenmemeli.

### Kabul edilenler — Faz 2 tasarımı (2026-11-05)
Kullanıcı üç noktayı onayladı: EWMA α=0.2, uyarı seviyeleri (sınırlı %90 doluluk, sınırsız 20 ürün), 1 birim = 1 dk. Parametreler ayarlanabilir kalır; backtest sonuçlarına göre değişebilir.

**ADR-008 — Gözlem arayüzü: `Reading` akışı.**
- *Karar:* Bir `Monitor` her `Δt` simülasyon süresinde (varsayılan 1 birim) her istasyon için `Reading` üretir: pencere içi varış, tamamlanan, busy süresi, bloke süresi, anlık kuyruk. Tahmin motoru yalnızca `Reading` tüketir (`forecast/`, saf Python, simülatörü import etmez).
- *Gerekçe:* §2 ilkesi; aynı tahmin kodu ileride CSV/sensör verisiyle çalışır; tahmin bağımsız test edilir.
- *Zaman birimi:* 1 simülasyon birimi = 1 dakika (CLI'da "dk" bu kabulle yazılır).
- *Reddedilen:* Tahminin doğrudan `Station` nesnelerini okuması (hızlı ama simülasyona bağlar, gerçek veriyle kullanılamaz).

**ADR-009 — Kestirim: pencere başına hız + EWMA, μ busy süresine bölünür.**
- *Karar:* `λ̂` = pencere varışı / Δt, `μ̂` = tamamlanan / busy süresi (busy ≈ 0 ise önceki değer korunur). İkisi de EWMA ile yumuşatılır: `x̂ ← α·x + (1-α)·x̂`, varsayılan α = 0.2. Parametreler ayarlanabilir; backtest ile seçilir.
- *Gerekçe:* Basit, tek satır, yeni veriye kayan pencereden hızlı tepki verir, bellek tutmaz. μ'yu throughput'tan değil busy süresinden almak şart (§3); aksi halde darboğaz görünmez.
- *Reddedilen:* Kayan pencere ortalaması (iki parametre, ani değişimde gecikmeli, eski veriyi eşit sayar). Kalman/ML (öğrenme projesi için aşırı, açıklaması zor).

**ADR-010 — Projeksiyon: doğrusal akış dengesi; sınırlı tamponda doluluk, sınırsızda `θ` seviyesi.**
- *Karar:* `t_eşik = (θ − Q)/(λ̂ − μ̂)`. Sınırlı tamponda `θ = fraction · kapasite` (varsayılan %90). Sınırsız tamponda kapasite olmadığından kullanıcı bir uyarı seviyesi verir (varsayılan: 20 ürün). `t_eşik ≤ horizon` (varsayılan 30 dk) ise uyarı. `λ̂ ≤ μ̂` ise uyarı yok.
- *Bloke yayılımı:* İstasyon dolup yukarıyı bloke edince ona ayrıca uyarı verilmez; uyarı darboğaz istasyonu için verilir ve öneri metni yukarıdaki yayılımı belirtir. Kademeli yayılım simülasyonu bu aşamada yok.
- *Öneri kuralı:* Gerekli μ artışı `%((λ̂/μ̂ − 1)·100)`; alternatif olarak giriş hızını `μ̂`'ya indirmek. Metin: "C istasyonunda ~28 dk sonra yığılma bekleniyor; hızını %33 artırın veya girişi %25 yavaşlatın."
- *Gerekçe:* Açıklanabilir, formülü uyarıda gösterilebilir. Sapma kaynağı net: gürültü yüzünden ρ<1'de bile geçici yığılmayı kaçırır (ADR-011 bunu ele alır).
- *Reddedilen:* Doğrudan ileri simülasyon (Monte Carlo) ilk adım olarak: doğru ama önce basit yöntemin nerede yanıldığını görmek istiyoruz.

**ADR-011 — Doğrulama: senaryolu backtest; Monte Carlo ikinci aşama.**
- *Karar:* Simülasyona zamanla değişen hız senaryosu eklenir (T anında istasyon hızı düşer; `Station.service_time` değiştirilir). Backtest ölçütleri: **ön uyarı süresi** (gerçek eşik aşımı − uyarı zamanı), **kaçırma oranı**, **yanlış alarm oranı** (uyarı verilip horizon içinde eşik aşılmaması). Faz 2'nin çıkış kriteri bunlara bağlanır. Sonuç yetersizse ikinci aşamada Monte Carlo ("30 dk içinde taşma olasılığı %X") eklenir.
- *Gerekçe:* Hatayı sayıya dökmeden "iyi tahmin" iddiası boş olur; ilk yöntemin zayıflığı ölçülünce Monte Carlo'nun değeri kanıtlanır.

### Faz 2 uygulama bulguları (2026-11-05)

**ADR-012 — Backtest sonucu: saf akış tahmini gürültüde yanlış alarm üretiyor (ADR-014/015 ile çözüldü).**
- *Uygulanan sapmalar:* (1) ADR-009'daki μ̂, pencere başına `tamamlanan/busy` oranının EWMA'sı olarak yazılmıştı; 1 dk pencerede 0 veya 1 tamamlanma olduğundan oran 0 ile çok büyük değerler arasında zıpladı (sıfıra bölme hatası + %94 yanlış alarm). Şimdi pay ve payda ayrı EWMA'lanıp sonradan bölünüyor. (2) `confirm=5`: koşul üst üste 5 okuma sürmeden alarm yok (debounce). (3) Aynı istasyon için tekrar alarm, 5 sakin okumadan sonra (`rearm`).
- *Ölçüm* (hat 4 5 4 3 4, varış 6, C istasyonu t=500'de 3× yavaşlıyor, 20 seed, α=0.2, horizon 30, eşik 20 ürün): 27 aşım, ön uyarı 24, **kaçırma %11, medyan ön uyarı 14.5 dk, yanlış alarm %75** (124 alarm). Debounce ve düşük α yanlış alarmı düşürüyor ama kaçırmayı artırıyor (α=0.05, confirm=10: yanlış alarm %58, kaçırma %37). Ödünleşim var, ayar tek başına çözmüyor.
- *Neden:* λ̂ ve μ̂ yalnızca ~5-10 dakikalık veriden kestiriliyor ve o aralıkta 1-2 olay var. Kestirimler arada absürt değerlere gidiyor (örn. μ̂=0.006) ve öneri yüzdeleri anlamsızlaşıyor. Küçük tamponda (kapasite 5) "dolu" zaten sık, doğal bir olay: aşım sayısı çok yüksek, tahmin anlamsız.
- *Öneri (güncellendi, aşağıdaki ADR-013'te denendi):* (a) güvenilirlik eşiği, (b) Monte Carlo, (c) öneri yüzdelerini kırpma.

**ADR-013 — Güvenilirlik eşiği ve Monte Carlo denendi: yanlış alarm düşmedi (2026-11-05, uygulandı; varsayılanlar değişmedi).**
- *Güvenilirlik eşiği* (`min_events`): kestirimin dayandığı olay sayısı (`EWMA'lanmış pencere sayısı / α`) eşiğin altındaysa alarm yok. α=0.2'de bellek ~5 dk ≈ 1 olay olduğundan `min_events≥2` tüm alarmları susturuyor; düşük α'da ise seçilim yanlılığı yüzünden yanlış alarmı artırabiliyor (α=0.05, `min_events=2`: %99), çünkü "çok olay gördüm" koşulu şişmiş kestirimleri geçiriyor. Varsayılan kapalı (0). Öneri yüzdeleri `>200%` olarak kırpılıyor (bu kalıcı fayda).
- *Monte Carlo* (`forecast/montecarlo.py`): kuyruk λ̂, μ̂ ile ileri M/M/1 olarak 200 yol simüle edilir, `P(taşma)` hesaplanır; alarm `P ≥ prob_threshold`. İsteğe bağlı: λ ve μ olay sayısına bağlı Gamma'dan örneklenir (`mc_uncertainty`). Aynı backtest (20 seed, C 3× yavaşlıyor / yavaşlama yok):

| Yöntem | Kaçırma | Yanlış alarm | Medyan ön uyarı | Süre |
|---|---|---|---|---|
| Akış (varsayılan) | %11 / %0 | %75 / %86 | 14.5 / 13 dk | ~1 sn |
| MC P≥0.5 | %11 / %0 | %78 / %87 | 13.5 / 17 dk | ~60-80 sn |
| MC P≥0.8 | %22 / %12 | %66 / %74 | 14 / 12 dk | ~50-70 sn |
| MC P≥0.95 | %44 / %50 | %66 / %75 | 5 / 3 dk | ~50-90 sn |
| MC belirsizlikli P≥0.5 | %19 / %0 | %72 / %79 | 14.5 / 15 dk | ~70-100 sn |
| MC belirsizlikli P≥0.8 | %70 / %88 | %78 / %92 | 7.5 / 2 dk | ~70-100 sn |

- *Sonuç:* Monte Carlo ~60× yavaş ve yanlış alarmı anlamlı düşürmedi; eşiği yükseltmek kaçırmayı artırıyor. Yani süreç gürültüsü (rastgele varış/servis) asıl sorun değil görünüyor.
- *Hipotez (doğrulanmadı):* Asıl sorun kestirim kalitesi (λ̂, μ̂ hatalı) ve/veya yanlış alarm tanımı (ufuk içinde Q≥20 olmayan her alarm yanlış sayılıyor; Q eşiğe yaklaşıp dönen durumlar da yanlış sayılıyor). Doğrulamak için: MC'yi gerçek (oracle) λ, μ ile çalıştırıp kalibrasyonu ölç; ve "yakın ıska" sınıfı ekle.
- *Karar bekliyor:* Varsayılan yöntem akış tahmini kalır. Sıradaki adım olarak oracle kalibrasyon deneyi öneriliyor.

**ADR-014 — İki deney: yanlış alarmın kaynağı kestirim gürültüsü; model sağlam (2026-11-05).** ADR-013'ün iki hipotezi test edildi (`examples/calibration.py`, `examples/estimator_noise.py`, `backtest.py` near-miss sınıfı).
- *Deney 2 — yanlış alarm tanımı:* "Ufukta Q≥θ olmadı" tanımı abartılı. Yanlış alarmlar `yakın ıska` (kuyruk eşiğin ≥%75'ine ulaştı) ve `saf yanlış alarm` olarak ayrıldı. Hat 4 5 4 3 4, 20 seed, α=0.2: yavaşlamalı hatta 124 alarmdan 31 isabet, 62 yakın ıska, **31 saf yanlış (%25)**; yavaşlamasız hatta 72 alarmdan 10 isabet, 31 yakın ıska, 31 saf (%43). α=0.05: 69 alarmdan 27 isabet, 40 yakın ıska, **2 saf (%3)**; yavaşlamasız 22 alarmdan 0 saf. Yani %75-86 yanlış alarm rakamının büyük kısmı "eşiğe yaklaşıp dönen" durumlardı, gerçekten temelsiz alarm azdı (özellikle düşük α'da). Eşik %50 alınınca saf yanlış alarm daha da düşüyor (%5-14 / α=0.2).
- *Deney 1 — kalibrasyon (oracle):* 28 294 tahmin (10 seed, 3 dk'da bir). Monte Carlo **gerçek λ, μ ile kalibre**: "%49" → %52 gerçekleşti, "%90" → %92; Brier 0.0025 (taban oran tahmini: 0.0055). **Kestirilen λ̂, μ̂ ile aşırı özgüvenli**: α=0.2'de "%98" → yalnızca %46 gerçekleşti, "%87" → %23; Brier 0.0100, yani taban orandan kötü. α=0.05'te Brier 0.0038, "%98" → %94, "%87" → %69, orta bantlar hâlâ aşırı özgüvenli (%50 → %22).
- *Neden:* Kestirimler çok gürültülü. Gerçeğe oran (p10 / p50 / p90): α=0.2 → λ̂ 0.08 / 0.81 / 2.13, μ̂ 0.13 / 1.12 / 3.08 (μ̂ ortalaması 1.57, sağa yanlı); α=0.05 → λ̂ 0.48 / 0.94 / 1.49, μ̂ 0.54 / 1.02 / 1.74; α=0.02 → λ̂ 0.61 / 0.94 / 1.25, μ̂ 0.68 / 1.00 / 1.41. 1 dk pencere + α=0.2 çok az olaya dayanıyor.
- *Sonuç:* Tahmin modeli (akış + Monte Carlo) doğru; darboğaz kestirim kalitesi. ADR-013'teki Monte Carlo'nun işe yaramamasının nedeni de buydu. **Öneri:** varsayılan α'yı 0.2'den ~0.05'e çekmek (kestirim ~2-3× daha az dağınık, saf yanlış alarm ~%3), bedel: yavaşlamaya tepki gecikir (ön uyarı süresini backtest'le yeniden ölç). Bu ADR-009'daki onaylı α=0.2'yi değiştireceği için karar kullanıcıda; kod şimdilik α=0.2'de. Ek fikir: μ̂ için sağa yanlılığı azaltan daha kararlı kestirim.

**ADR-015 — α 0.2'den 0.05'e çekildi; ön uyarı yeniden ölçüldü (2026-11-05, kullanıcı onayıyla).** ADR-009'daki α=0.2'nin yerine `AlertConfig.alpha` ve `Estimator.alpha` varsayılanı 0.05 oldu (`examples/alpha_comparison.py`; hat 4 5 4 3 4, varış 6, C t=500'de yavaşlıyor, 20 seed, akış yöntemi, ufuk 30 dk, eşik 20).

| Senaryo | α | Aşım | Kaçırma | Ön uyarı p10/p50 (dk) | Alarm | Saf yanlış alarm | Tepki gecikmesi p50/p90 (dk) |
|---|---|---|---|---|---|---|---|
| C ×2 | 0.2 / 0.05 | 29 | %17 / %21 | 3/11 / 3/9 | 162 / 89 | %19 / %3 | 236/457 / 272/523 |
| C ×3 | 0.2 / 0.05 | 27 | %11 / %22 | 6/14 / 1/20 | 124 / 69 | %25 / %3 | 154/240 / 156/284 |
| C ×5 | 0.2 / 0.05 | 27 | %7 / %7 | 3/13 / 3/13 | 88 / 49 | %27 / %0 | 114/191 / 116/194 |
| yavaşlama yok | 0.2 / 0.05 | 8 | %0 / %12 | 3/13 / 1/6 | 72 / 22 | %43 / %0 | n/a |

- *Kazanç:* Alarm sayısı yaklaşık yarıya indi, saf yanlış alarm %19-43'ten %0-3'e düştü. Medyan ön uyarı süresi 3 senaryoda aynı veya biraz farklı (×3'te 14→20 dk, ×2'de 11→9 dk, ×5'te 13).
- *Bedel:* Kaçırma ×2'de %17→21, ×3'te %11→22, yavaşlamasız hatta %0→12 (8 aşımdan 1'i). Aşım sayıları küçük (8-29): farklar 1-3 aşıma denk geliyor, istatistiksel olarak zayıf. p10 ön uyarı bazı durumlarda 1-3 dk: en kötü %10'luk dilimde uyarı aşımdan hemen önce geliyor.
- *Beklenenin aksine:* Yavaşlamadan ilk alarma kadar geçen süre (tepki gecikmesi) α'dan neredeyse etkilenmedi (×3'te 154 vs 156 dk). Gecikmenin asıl nedeni kestirim değil, kuyruğun 30 dk ufkuna girecek kadar dolması gerekmesi. Ön uyarı süresi (aşımdan ne kadar önce) bu tasarımda zaten ufukla sınırlı.
- *200 seed ile doğrulama* (`examples/seed_study.py`; aynı seed'ler iki α için eşleştirilmiş, seed bazlı bootstrap, %95 GA; fark = α0.05 − α0.2). `*` = GA sıfırı dışlıyor:

| Senaryo | Kaçırma | Saf yanlış alarm | Alarm/koşu | Medyan ön uyarı |
|---|---|---|---|---|
| C ×2 (260 aşım) | %11.2 → %18.5 (+7.3, [3.2, 11.5]) * | %16.1 → %2.4 (−13.7) * | 7.6 → 4.6 * | 13 → 12 dk (fark anlamsız) |
| C ×3 (250) | %13.2 → %23.6 (+10.4, [5.4, 15.5]) * | %20.8 → %2.6 (−18.2) * | 5.6 → 3.3 * | 13 → 13 dk |
| C ×5 (246) | %9.8 → %17.1 (+7.3, [3.7, 11.1]) * | %21.5 → %2.5 (−19.0) * | 5.1 → 2.8 * | 14 → 14 dk |
| yavaşlama yok (47) | %6.4 → %10.6 (+4.3, [0.0, 10.3]) | %43.7 → %4.5 (−39.2) * | 3.2 → 1.1 * | 15 → 8 dk (−7) * |

- *Değerlendirme:* 20 seed'lik ilk ölçüm yönü doğru gösterdi ama kaçırma artışı orada gürültüden ayırt edilemiyordu; 200 seed'de **kaçırma artışı gerçek** (+7…+10 puan), **yanlış alarm düşüşü de gerçek** (−14…−39 puan), alarm sayısı ~%40-65 azaldı. Yavaşlamalı senaryolarda medyan ön uyarı süresi değişmedi (12-14 dk). Kontrol hattında (yavaşlama yok) ön uyarı 15→8 dk kısaldı (az örnek: 47 aşım). Net: α=0.05 daha sessiz ve güvenilir, ama her 5-6 aşımdan ~1'ini ön uyarısız kaçırıyor (%17-24, önceden %10-13).
- *Geriye kalan:* Kaçırılan aşımların bir kısmı ani sıçramalardır; yavaş kestirimle yakalanamıyor. Olası iyileştirme: ikinci, hızlı bir dedektör (yüksek α) veya kuyruk eğiminin doğrudan izlenmesi. Aynı backtest'te `--backtest 50` başlığı hâlâ "%62 yanlış alarm" gösteriyor; bunun ~%60'ı yakın ıska, saf yanlış alarm yalnızca %2 (başlık bu ayrımı belirtiyor).

**ADR-016 — Faz 2 kapatıldı; kaçırma oranı bilinen sınırlama olarak kabul edildi (2026-11-05, kullanıcı kararı).** Gerekçe: α=0.05 ile saf yanlış alarm %2-5, medyan ön uyarı 12-14 dk, 200 seed'le doğrulandı (ADR-015). Kalan kaçırma (%17-24) çoğunlukla ani sıçramalar. Hızlı ikinci dedektör ertelendi: dashboard gerçek kullanımda neyin gerçekten eksik olduğunu gösterecek, optimizasyon bundan sonra daha bilgili yapılır. Geri dönüş noktası: ROADMAP Faz 2 son madde.

**ADR-017 — Faz 3: canlı akış Streamlit içinde adım adım; paket `linesim` olarak yeniden adlandırıldı (2026-11-05, kullanıcı onayıyla).**
- *Canlı akış:* `LiveSession` (`live.py`) simülasyonu, izleyiciyi ve uyarı motorunu tutar; `advance(dt)` simülasyonu `dt` dk ilerletir. Dashboard `st.fragment(run_every=1)` ile her saniye çağırır. Tek süreç, WebSocket/SSE gerekmedi. Durum/renk mantığı (`station_status`) UI'dan bağımsız ve testli: kırmızı = kuyruk eşikte, sarı = son `horizon` dk içinde uyarı var, yeşil = diğer. Adım adım ilerletmenin tek seferlik koşuyla birebir aynı sonucu verdiği test edildi (determinizm). Gerçek sensör verisi sonra gerekirse tahmin kodu değişmeden eklenir (§2). Reddedilen: ayrı FastAPI+SSE (iki süreç, kurulum karmaşası).
- *Yeniden adlandırma:* eski paket adı `bottleneck`, pandas'ın isteğe bağlı import ettiği aynı adlı kütüphaneyle çakışıyordu (`import pandas` → `ImportError: Can't determine version for bottleneck`); Streamlit grafikleri pandas kullandığından dashboard açılmıyordu. `src/linesim/`, CLI `python -m linesim`. Sahte `__version__` hack'i reddedildi.

**ADR-018 — Türkçe dil desteği (`i18n.py`); tarayıcıda test edildi (2026-11-06).**
- *Tasarım:* Uyarı cümlesi saklanmaz, rakamlardan üretilir: `Alert.describe(lang)` → `i18n.suggestion`. Dil değişince eski uyarılar da yeni dilde görünür. `Alert.suggestion` hep İngilizce kalır (CLI ve testler buna bağlı). Arayüz metinleri `i18n.TEXT` içinde, anahtar eşitliği testli. Varsayılan dil Türkçe (`app.DEFAULT_LANG`). Her widget'a sabit `key` verildi, yoksa Streamlit widget'ı etiketiyle tanır ve dil değişince değerler sıfırlanırdı.
- *Tarayıcı testi (Playwright, headless Chromium, proje dışı geçici venv):* başlat, yavaşlamayı aç/kapat + yeniden başlat, çalıştır: hata kutusu 0 (kullanıcının bildirdiği çökme düzeltmesi doğrulandı). Duraklat/Devam: düğme etiketi tıklamadan önceki duruma göre çiziliyordu, `on_click` callback ile düzeltildi, duraklayınca zaman donuyor.
- **Eski sorun (ADR-022 ile çözüldü):** Simülasyon çalışırken kenar çubuğundaki dil açılır listesi açılmıyor (liste öğeleri 0), duraklatılınca açılıyor (2). Şüphe: `st.fragment(run_every=1)` her saniye yenilenirken tarayıcıda açık popover kapanıyor/odak kayıyor. Aynı sorun tüm kenar çubuğu açılır listelerini etkiler. Denenecek: (a) dil seçimini açılır liste yerine `st.radio`/`st.segmented_control` yap, (b) yenileme sıklığını artır/azalt, (c) fragment'i yalnız ana alana sınırla ve kenar çubuğu etkileşiminde otomatik duraklat. Doğrulama: `probe2` mantığı (çalışırken ve duraklıyken `option` sayısı).

**ADR-019 — İstasyon sayısı alanı ve otomatik hat (2026-11-07).**
- *Karar:* Kenar çubuğunda "İstasyon sayısı" alanı (yavaşlayan istasyon kutusunun altında). Boş bırakılırsa 4-6 istasyon seed'den üretilir. İşlem süresi kutusu varsayılan olarak boş: yazılırsa hattı o belirler, boşsa süreler (3-5 dk) seed'den üretilir. Sayı ile süre sayısı uyuşmazsa hata.
- *Neden:* Dolu varsayılan süreler otomatik atamayı imkansız kılardı. Mantık `live.resolve_means` içinde, UI'sız ve testli; kendi `random.Random(seed)` akışını kullanır, simülasyonun rastgelelik akışına dokunmaz.
- *Test:* 4 birim test + tarayıcıda (Playwright) boş/9/4 süre/uyuşmazlık/olmayan yavaşlama istasyonu doğrulandı.

**ADR-020 — Çözüm önerisi, uygulama ve rastgele arızalar (`control.py`) (2026-11-07).**
- *Akış:* Uyarı gelince istasyon için bir *episode* açılır ve 4 çözümden rastgele 2'si sunulur: hızı %20-60 artır, ek istasyon (C2, C'nin kuyruğunu paylaşır, çıkışı aynı sonraki istasyona verir), önceki istasyonları %10-30 yavaşlat, fazla ürünleri depoya aktar (aynı istasyona geri döner). Kullanıcı tıklar, simülasyon akmaya devam eder. Çözüm uygulanıp `retry_after` dk sonra sorun sürüyorsa yeni 2 çözüm sunulur; o episode'da uygulanmış çözüm tekrar sunulmaz. Kuyruk 3 dk üst üste eşiğin yarısının altında kalırsa (depoda bu sırada ürün çevrilmiyorsa) tüm çözümler geri alınır: hız, ek istasyon kapanır (tuttuğu ürünü bitirip), depo azar azar (dakikada 2) boşalır.
- *Süre farkı:* `jittered(mean, ±0.5)` yalnız canlı oturumda; backtest/CLI üstel dağılımda kaldı, böylece ADR-015/016 sonuçları geçerli.
- *Kayma:* sakin `calm_after` dk geçince seed'li rastgele bir istasyon 120-240 dk boyunca x2.5-3.5 yavaşlar; darboğaz hatta dolaşır.
- *Tasarım:* tüm değişiklikler adlandırılmış çarpanlar (`Station.factors`, `Line.arrival_factors`) olarak yapılır, böylece her çözüm kendi anahtarıyla geri alınır. Kontrolcünün rastgeleliği simülasyonunkinden ayrı (`seed + 10_007`). `LiveSession(respond=False, jitter=None)` varsayılanı eskisiyle birebir aynı (testli).
- *Varsayımlar (2026-11-09: kullanıcı "tüm adımları yap" dedi, bu üçlü olduğu gibi kabul edildi; itiraz edilirse geri açılır):* (1) "arkasındaki istasyonlar" = kuyruğu besleyen *önceki* istasyonlar (aşağı akıştakileri yavaşlatmak kuyruğu büyütürdü). (2) "1 dk" tekrar süresi benzetim dakikası olarak ele alındı ve kullanıcı kararıyla `retry_after=30` yapıldı (10 dk gerçek zamanda ~1 sn: çözüm etki etmeden yeni pencere açılıyordu). (3) Hız artırma da sorun bitince geri alınır. (4) Ek istasyon, arızadan etkilenmez (yeni makine).
- *Bilinen sınırlama (ADR-021 ile hafifledi):* Kalıcı yavaşlama (bitiş süresi verilmezse) geçici çözümlerle giderilemez: çözümler geri alınınca yığılma yeniden başlar ve depo boşalamaz (tarayıcı testinde depo 101'e çıktı).
- *Arayüz:* Sorunlu istasyon (sarı/kırmızı) CSS ile atar (kırmızı daha hızlı ve güçlü) ve köşesinde sarı üçgen ünlem taşır. Çözüm önerisi, başlık ve duraklat düğmesinin altında, hat şemasının üstünde pop-up tarzı bir pencerede (`st.container(key="fixwin")`, `sticky`, açılış animasyonu) çıkar. `st.dialog` (modal) denenmedi: sürekli yenilenen fragment içinde yeniden açılma/kapanma riski var. Streamlit metni yerinde günceller, eleman yeniden yaratılmaz, bu yüzden CSS animasyonu her saniyelik yenilemede kesintisiz sürer (tarayıcıda ölçüldü).
- *Renk eşikleri (kullanıcı kararı, 2026-11-07):* istasyon rengi artık yalnız kuyruk uzunluğuna bağlı: 0-20 yeşil, 21-30 sarı, 31+ kırmızı (`live.station_status`, uyarı seviyesi 20 ve 1.5 katı). Sınırlı tamponda tamamen dolu istasyon her zaman kırmızı. Önceki "taze uyarı = sarı" kuralı kalktı: tahmini uyarı artık renk değil, çözüm penceresi ve uyarı paneli ile gösterilir.
- *"Bir şey yapma":* penceredeki 3. seçenek. Öneriyi kapatır, sorun sürerse `retry_after` dk sonra yeni 2 seçenek gelir (hiç çözüm uygulanmamış episode'da da).
- *Simülasyon beklemesi:* Çözüm önerisi çıktığı anda simülasyon durur (`LiveSession.advance(stop_on_proposal=True)` 1 dk'lık adımlarla ilerler, öneri görünce durur; arayüz öneri varken ilerletmez). Seçim (uygula veya "bir şey yapma") yapılınca kendiliğinden devam eder. Kullanıcının Duraklat düğmesinden bağımsızdır. Pencere düğmeleri açık/koyu temada okunsun diye arka plan ve yazı rengi açıkça verilir.
- *Yeni uyarı oku:* uyarı panelinde yeni uyarının yanında 6 sn (gerçek zaman) yanıp sönen aşağı ok.
- *Test:* 15 yeni test (motor: ek istasyon/depo ürün korunumu; denetleyici: öneri, kabul, tekrar, geri alma, arıza, determinizm). Tarayıcıda (Playwright) öneri kartı, tıklama, olay günlüğü, geri alma doğrulandı.

**ADR-021 — Yavaşlamaya bitiş süresi, istasyon detayı ve what-if (2026-11-09).**
- *Bitiş süresi:* `slow_down(line, station, at, factor, duration=None)`: `duration` verilirse istasyon `at + duration`'da eski hızına döner, verilmezse kalıcı. `Scenario.slow_for`, CLI `--slow-for`, kenar çubuğunda "Yavaşlama süresi" (varsayılan 120 dk). Seçenek B (varsayılanı kapat) reddedildi: senaryo kaybolurdu. Not: kısa yavaşlama (ör. 200 dk, x3) kuyruğu ~17'de bırakır, eşik 20'yi geçmez, bu yüzden uyarı çıkmaz; bu doğru davranıştır.
- *İstasyon detayı:* `AlertEngine.estimates` son λ̂/μ̂'yı tutar; `LiveSession.estimate/projection/time_to_alarm/worst_station`; saf fonksiyon `project_queue` (ADR-010 akışkan modeli, 0 ile tampon kapasitesi arasında kırpılır). Kullanıcı boş bırakırsa en yoğun istasyon gösterilir. İstasyon seçici `st.segmented_control` (açılır liste değil: `run_every` yenilemesinde açık liste kapanıyor, ROADMAP'teki sorun).
- *What-if:* kaydırıcı μ̂'yı (1 + x) ile çarpıp tahmini yeniden çizer ve alarma kalan süreyi gösterir. Simülasyonu değiştirmez; gerçek müdahale ADR-020 pencere önerileridir.
- *Gözlem:* μ̂ kısa pencerede çok oynak (seed 7, C istasyonu: 0.025-0.213 arası), kartlardaki sayılar bu yüzden zıplayabilir. Bilinen EWMA sınırlaması (ADR-015/016).
- *Test:* 11 yeni test (süreli yavaşlama, `project_queue`, canlı kestirim/projeksiyon/what-if, senaryo dosyaları + CLI). Tarayıcıda (Playwright) detay bölümü, istasyon seçici ve what-if kaydırıcısı doğrulandı.

**ADR-022 — Hızlı ikinci dedektör (kaçırmayı düşürme) ve dil seçicisi (2026-11-11, kullanıcının "ertelenen 2 işi yap" talimatı).**
- *Kaçırma:* `AlertConfig.fast_alpha=0.2` ikinci bir `Estimator` çalıştırır; yalnızca yavaş dedektör (α=0.05) sessizken devreye girer. Gürültü yüzünden yanlış alarmı geri getirmesin diye kuyruk zaten alarm seviyesinin `fast_queue_fraction=0.7`'sine ulaşmış olmalı, aynı `min_events` kapısı ve `confirm` debounce'u geçerli. Alarm hızlı dedektörden geliyorsa uyarıdaki λ̂/μ̂ da hızlı kestirimdir (metin tutarlı kalır).
- *Ölçüm* (`examples/fast_detector.py`; hat 4 5 4 3 4, varış 6, C istasyonu t=500'de yavaşlıyor; 100 seed'le ayar seçildi, **seçimde kullanılmayan 200 yeni seed'le** doğrulandı): kaçırma C×2 %26→16, C×3 %14→11, C×5 %17→13, yavaşlamasız %23→15; saf yanlış alarm değişmedi (%1-7); medyan ön uyarı 12-14 → 14-16 dk; alarm sayısı ~%25 arttı (kalan tekrarlar rearm ile sınırlı). Kuyruk eşiği düşük tutulunca (0.3-0.5) saf yanlış alarm %10-24'e fırlıyor: eşik 0.7 ödünleşimin dengesi.
- *Hâlâ kalan:* Kaçırma sıfır değil (%11-16): kuyruk 0.7×seviyenin altındayken ufka giren ani sıçramalar. Daha fazlası ancak yanlış alarm pahasına.
- *Dil seçicisi:* Kenar çubuğundaki açılır liste `st.segmented_control` ile değiştirildi. Kök neden fragment değildi (ADR-018 şüphesi yanlış): Başlat'tan sonra ilk tıklamada baseweb listesi 16 ms içinde açılıp kapanıyor (odak taşınınca açılıp tıklama geri kapatıyor); duraklatınca da aynı, ikinci tıklamada açılıyor. Odağı JS ile bırakmak işe yaramadı. İki dil için buton seçici popover içermediği için sorunsuz; iki dilden fazlası gelirse yeniden değerlendirilir. Boş seçim (iki kez tıklama) varsayılan dile döner.

**ADR-023 — Proje saf simülasyon olarak kalır; yayın öncesi düzeltmeler (2026-12-24, kullanıcı kararı).**
- *Karar:* CSV/HTTP/MQTT/sensör girişi yapılmayacak (ADR-003'teki "sonra CSV replay" iptal). *Gerekçe:* gerçek hat verisi yok ve bulunması beklenmiyor; proje simülasyon olarak bütün. `Reading` arayüzü korunur, çünkü tahminin gerçek hızları görmesini engeller ve testi kolaylaştırır.
- *Hata düzeltmesi:* `slow_down`, `Station.service_time`'ı sarmalıyordu; ek istasyon (C2) bu sarmalanmış hızı kopyaladığı için yavaşlamayı devralıyordu (4 dk yerine ~12 dk). Artık yavaşlama adlandırılmış bir çarpan (`Station.factors`), C2 normal hızda çalışıyor (ADR-020 varsayım 4). Regresyon testi var. Backtest ek istasyon kullanmadığından ADR-012..022 ölçümleri etkilenmez.
- *Diğer:* hatalı `--slow`/`--scenario` girdisi anlaşılır mesaj verir; ölçümler istasyon bazında da tutulur, dashboard yenilemesi uzun koşuda yavaşlamaz; `tests/test_app.py` dashboard'u tarayıcısız çalıştırır.

## 8. Kurulum Notları
- Makinede Python 3.11.9 var. `uv` pip ile kurulu: komutlar `python -m uv ...`.
- Proje klasörü başta `Ürün yönetim` idi. `uv`'nin editable `.pth` dosyası UTF-8, Python 3.11 Windows'ta bunu sistem kod sayfasıyla okuyor ve paket import edilemiyordu. Çözüm: ASCII adlı `urun-yonetimi`. **Yola ASCII olmayan karakter koyma.**
- Çalıştırma: `python -m uv run pytest` · `python -m uv run ruff check .` · `python -m uv run python -m linesim --means 4 5 8 3 4 --arrival 6 --buffer 5 --plot chart.png`
- Matplotlib isteğe bağlı `plot` ekstrasında (`uv sync --extra plot`); dev grubunda da var.

## 9. Klasör Yapısı (güncel)
```
src/linesim/
  domain/      # Item, Buffer, Reading
  sim/         # engine, distributions, station, line, monitor, scenario
  forecast/    # estimator, projection, montecarlo, alerts (simülatörü import etmez)
  backtest.py  # senaryo + ground truth + kaçırma/yanlış alarm/ön uyarı ölçümü
  report.py    # tablo + grafik
  cli.py       # python -m linesim
  i18n.py      # TR/EN arayüz metinleri + uyarı cümlesi (rakamlardan üretilir)
  presets.py   # scenarios/*.json okuyucu
  live.py      # LiveSession: adım adım ilerleyen simülasyon + renk durumu (UI'sız)
  control.py   # Controller: çözüm önerisi/uygulama/geri alma + rastgele arıza (UI'sız)
  app.py       # Streamlit dashboard: python -m uv run streamlit run src/linesim/app.py
tests/         # test_app (dashboard), test_control, test_engine, test_station, test_mm1, test_line, test_report, test_monitor, test_forecast, test_montecarlo, test_backtest
examples/      # demo_single_station.py, demo_line.py, calibration.py, estimator_noise.py, alpha_comparison.py, seed_study.py, fast_detector.py
scenarios/     # örnek hat konfigürasyonları (Faz 4)
```
