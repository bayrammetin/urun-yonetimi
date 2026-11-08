# ROADMAP

Durum: `[ ]` yapılacak · `[~]` sürüyor · `[x]` bitti

## Faz 0 — Planlama
- [x] Proje tanımı ve hafıza dosyaları
- [x] Açık kararlar: dil/stack, arayüz tipi (grafik arayüz: Streamlit, Faz 3) (bkz. ARCHITECTURE.md §6-7)
- [x] Repo yapısı, lisans, .gitignore, ilk commit

## Faz 1 — Simülasyon Çekirdeği (MVP'nin kalbi) ✅ TAMAM
Amaç: arayüz olmadan, komut satırında çalışan seri üretim hattı simülasyonu.
- [x] Veri modeli: Station, Buffer, Line (`sim/line.py`), sınırlı tampon + blocking
- [x] Ayrık olay (discrete-event) motoru: `sim/engine.py` (heapq + saat, deterministik sıralama)
- [x] Servis süresi dağılımları: sabit + üstel (normal Faz 2'de gerekirse); seed'li rastgelelik
- [x] Metrikler: kullanım, blocking oranı, ort. kuyruk, ort. bekleme süresi (Little yasası testli), throughput, darboğaz tespiti: kuyruk uzunluğu, kullanım oranı, throughput, bekleme süresi
- [x] Birim testler: M/M/1 analitik doğrulama (`tests/test_mm1.py`)
- [x] Çıktı: CLI tablo + matplotlib grafik (`python -m linesim --means ... --plot out.png`)

**Çıkış kriteri:** 4-5 istasyonlu hat simüle edilir, darboğaz doğru istasyon olarak bulunur. ✅ (sınırsız ve sınırlı tamponla)

## Faz 2 — Proaktif Tahmin ve Uyarı ✅ KAPANDI (2026-11-05, ADR-016)
Amaç: "X dk sonra Y istasyonunda yığılma" üretmek.
- [x] `Reading` + `Monitor`: simülasyondan periyodik ölçüm akışı (ADR-008)
- [x] Zamanla değişen hız senaryosu (T anında istasyon yavaşlar), backtest için
- [x] λ̂, μ̂ kestirimi: EWMA, μ̂ = tamamlanan / busy süresi (ADR-009)
- [x] İleri projeksiyon: eşiğe kalan süre `(θ−Q)/(λ̂−μ̂)` (ADR-010)
- [x] Uyarı kuralları + öneri motoru (hız artır % / girişi yavaşlat %)
- [x] Backtest: ön uyarı süresi, kaçırma ve yanlış alarm oranı (ADR-011)
- [x] Güvenilirlik eşiği (`min_events`) ve Monte Carlo taşma olasılığı kodlandı; yanlış alarmı düşürmedi (ADR-013)
- [x] Yanlış alarmın kaynağını bul: oracle MC kalibrasyonu + yakın ıska sınıfı → kaynak kestirim gürültüsü (ADR-014)
- [x] α=0.05'e çekildi, ön uyarı yeniden ölçüldü (ADR-015): saf yanlış alarm %0-3, kaçırma %7-22
- [x] 200 seed ile doğrulandı (ADR-015): kaçırma artışı (+7…+10 puan) ve yanlış alarm düşüşü (−14…−39 puan) gerçek
- [ ] (Ertelendi, Faz 3 sonrası) Kaçırmayı düşür: hızlı ikinci dedektör, μ̂ yanlılığı, MC kalibrasyonunu α=0.05'te tekrarla

**Çıkış kriteri:** Simüle edilen hatta, yığılmadan en az N dk önce doğru uyarı verilir; yanlış alarm oranı ölçülür. ✅ Medyan ön uyarı 12-14 dk, saf yanlış alarm %2-5, kaçırma %17-24 (200 seed, ADR-015). Bilinen sınırlama: ani sıçramalar yavaş kestirimle kaçabiliyor (ADR-016).

## Faz 3 — Canlı Veri Akışı ve Dashboard
- [ ] Veri girişi arayüzü (sentetik üretici + olası MQTT/HTTP/CSV)
- [x] Gerçek zamanlı akış: Streamlit içinde adım adım, `LiveSession` (ADR-017; WebSocket/SSE gerekmedi)
- [x] Dashboard ilk dilim: hat şeması, istasyon renkleri, kuyruk grafiği, uyarı paneli (`app.py`)
- [x] Türkçe/İngilizce arayüz ve uyarı metni (`i18n.py`, ADR-018)
- [ ] (Ertelendi, göze batmıyor) Açılır liste simülasyon çalışırken açılmıyor (ADR-018 açık sorun). Belirti: `Language / Dil` listesine tıklayınca liste açılmıyor (öğe sayısı 0), duraklatınca açılıyor (2); tüm kenar çubuğu açılır listelerini etkiliyor. Şüphe: `st.fragment(run_every=1)` yenilemesi. Ama kenar çubuğu fragment dışında, yani sebep başka olabilir. Rahatsız eder hale gelirse: önce `run_every=None` ile deney (liste açılıyorsa suçlu fragment), sonra yenileme sıklığı veya kenar çubuğu etkileşiminde otomatik duraklatma. `st.radio` seçeneği reddedildi (çok dil olursa uzar). Geçici çözüm: dili değiştirmeden önce Duraklat'a bas.
- [x] Dashboard iyileştirme: istasyon detayı (λ̂, μ̂, ρ, alarma kalan süre), ölçülen + tahmin çizgisi, alarm seviyesi (`LiveSession.estimate/projection`, ADR-021)
- [x] Renkler kuyruğa göre (0-20 yeşil, 21-30 sarı, 31+ kırmızı), üçüncü seçenek "Bir şey yapma", yeni uyarıda yanıp sönen ok, öneri çıkınca simülasyon seçime kadar bekler (ADR-020)
- [x] Kalıcı yavaşlama: isteğe bağlı bitiş süresi (`slow_down(..., duration)`, `--slow-for`, kenar çubuğunda "Yavaşlama süresi", varsayılan 120 dk; ADR-021)
- [x] Çözüm önerisi ve uygulama: uyarıda rastgele 2 çözüm (hız artır, ek istasyon, öncekileri yavaşlat, depo), kullanıcı seçer, sorun bitince geri alınır; rastgele arıza ile darboğaz kayar; ürün başına süre farkı (`control.py`, ADR-020)
- [x] "What-if": detay bölümünde hız artırma kaydırıcısı, tahmin çizgisi ve alarma kalan süre anında yeniden hesaplanır (simülasyona dokunmaz; ADR-021). Operatör ekleme ADR-020 önerilerinde (ek istasyon)

## Faz 4 — Cilalama ve GitHub Yayını
- [x] README: problem, ekran görüntüsü, hızlı başlangıç (GIF yok)
- [-] Docker: kapsam dışı bırakıldı (kullanıcı kararı, 2026-11-09)
- [x] Örnek senaryolar: `scenarios/*.json` + `--scenario` (`presets.py`)
- [~] CI (`.github/workflows/ci.yml`: ruff + pytest) ve `CONTRIBUTING.md` yazıldı; GitHub'a push edilince ilk çalışması izlenecek
- [ ] Demo videosu veya canlı demo

## Fikir Havuzu (şimdilik kapsam dışı)
- Paralel istasyonlar ve dallanan hatlar
- Makine arızası / bakım modelleme (MTBF/MTTR)
- Operatör vardiya ve beceri matrisi
- Makine öğrenmesi ile hız tahmini
- Gerçek sensör/PLC (OPC UA) entegrasyonu
- Çok hatlı fabrika görünümü, geçmiş veri analizi
