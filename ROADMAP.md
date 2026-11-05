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
- [x] Çıktı: CLI tablo + matplotlib grafik (`python -m bottleneck --means ... --plot out.png`)

**Çıkış kriteri:** 4-5 istasyonlu hat simüle edilir, darboğaz doğru istasyon olarak bulunur. ✅ (sınırsız ve sınırlı tamponla)

## Faz 2 — Proaktif Tahmin ve Uyarı
Amaç: "X dk sonra Y istasyonunda yığılma" üretmek.
- [ ] Anlık hız tahmini (kayan ortalama / EWMA) ile λ, μ kestirimi
- [ ] İleri projeksiyon: horizon boyunca tampon doluluğu tahmini
- [ ] Eşik tabanlı uyarı kuralları (tampon kapasitesine ulaşma süresi)
- [ ] Öneri motoru: bandı yavaşlat / operatör kaydır (basit kural tabanlı)
- [ ] Doğrulama: tahmin vs. gerçekleşen simülasyon sonucu (backtest)

**Çıkış kriteri:** Simüle edilen hatta, yığılmadan en az N dk önce doğru uyarı verilir; yanlış alarm oranı ölçülür.

## Faz 3 — Canlı Veri Akışı ve Dashboard
- [ ] Veri girişi arayüzü (sentetik üretici + olası MQTT/HTTP/CSV)
- [ ] Gerçek zamanlı akış (WebSocket / SSE)
- [ ] Web dashboard: hat şeması, istasyon renkleri (yeşil/sarı/kırmızı), kuyruk grafikleri, uyarı paneli
- [ ] "What-if": hızı değiştir / operatör ekle, sonucu anında gör

## Faz 4 — Cilalama ve GitHub Yayını
- [ ] README: problem, ekran görüntüleri/GIF, hızlı başlangıç
- [ ] Docker / tek komutla çalıştırma
- [ ] Örnek senaryolar (hazır hat konfigürasyonları)
- [ ] CI (test + lint), katkı rehberi
- [ ] Demo videosu veya canlı demo

## Fikir Havuzu (şimdilik kapsam dışı)
- Paralel istasyonlar ve dallanan hatlar
- Makine arızası / bakım modelleme (MTBF/MTTR)
- Operatör vardiya ve beceri matrisi
- Makine öğrenmesi ile hız tahmini
- Gerçek sensör/PLC (OPC UA) entegrasyonu
- Çok hatlı fabrika görünümü, geçmiş veri analizi
