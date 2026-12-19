# Hafta 2–8 – M03 Kinematik Analiz ve F04 Stres Alarmı: Final Raporu İçin Özet (Sinan Kabak)

Bu doküman, birleştirilmiş final teknik raporunda M03 (büyüme hesabı) ve F04 (erken su stresi alarmı)
bölümleri için hazırlandı. Ayrıntılar ilgili Trello kartlarında ve PR'larda.

## 1. M03'ün görevi

M02'nin verdiği ok haritasından (her pikselin iki kare arasında ne kadar kaydığı: u yatay, v dikey)
yaprağın **ne kadar büyüdüğünü** hesaplamak.

- **Büyüme hızı (diverjans):** div = ∂u/∂x + ∂v/∂y  [saat⁻¹]. Pozitif: yaprak genişliyor; sıfır:
  sadece kayma veya dönme; negatif: küçülme/sarkma. Düzgün büyümede (her yöne α oranında) div = 2α.
- **Dönme (curl):** curl = ∂v/∂x − ∂u/∂y. Yaprağın dönmesini büyümeden ayırmak için.
- Bitkinin yerinin değişmesi (kayma) büyüme sayılmaz: kaymada türev sıfırdır.

## 2. Yöntem

| Adım | Ne yapılıyor | Neden |
|---|---|---|
| Türev | `np.gradient` (merkezi fark) | Basit, cevabı bilinen ok haritalarında birebir doğru |
| Yumuşatma | Gauss, sigma = 2 | Türev gürültüyü büyütür; deneyde sigma 2–4 gürültüyü ~%40 azaltıp ortalamayı değiştirmedi, sigma 8 kenarda sahte küçülme üretti |
| Maskeli yumuşatma (Hafta 8) | Önce türev, sonra yalnızca yaprak pikselleriyle yumuşatma: G*(h·m) / G*(m), yaprağın en dış halkası hariç | Normal yumuşatma yaprak kenarında topraktaki sıfır hareketi de ortalamaya katıyordu |
| Güvenilir pikseller | 2 px daraltılmış yaprak maskesi (ADR-01) ∩ M02 güven ≥ 0,5 | Kenar ve akışın emin olmadığı yerler dışarıda |
| Sonuç | Güvenilir piksellerde diverjansın **ortancası** | Uç değerlere dayanıklı; yaprağın yarısından azı bozuksa doğru kalıyor |
| Uyarı | Güvenilir piksel oranı < %50 ise `WARN_LOW_CONFIDENCE` | Rapor Bölüm 4, "sorun olursa" sütunu |

Kod: `src/m03/kinematics.py` (`compute_divergence`, `compute_curl`, `_maskeli_yumusat`,
`compute_boundary_flux`, `green_check`), `src/m03/analyzer.py` (`KinematicAnalyzer.analyze`).

## 3. Doğrulama

**3.1 Cevabı bilinen ok haritaları (birim testleri):** kayma → div = 0; büyüme α ∈ {0,01; 0,025; 0,05}
→ div = 2α; dönme → div = 0, curl = 2α; küçülme → div < 0. Hepsi geçiyor.

**3.2 Green teoremi (iç tutarlılık):** Yaprak içindeki diverjansların toplamı, yaprak sınırından dışarı
akan hareketin toplamına eşit olmalı. Uyum = 1 − |fark| / büyük olan; hedef ≥ 0,95. Büyümede,
kaymada, dönmede ve rastgele oklarda uyum ≥ 0,99. Bu hesabın **tutarlı** olduğunu gösterir; **doğru**
olduğunu 3.1 ve 3.3 gösterir.

**R01 bulgusu (sınırdan ölçüm, C planı):** Yaprağın düz iç kısmında akış hareketi göremezse (iç
%75'i sıfırlandığında) içeriden ortanca 0 çıkıyor, sınırdan büyüme ise doğru değeri buluyor. Bu
yüzden `green_check` sınırdan büyüme hızını da veriyor.

**3.3 Doğruluk (F03: hata ≤ %5), Ahmet Eren'in testleriyle (düzgün olmayan büyüme, 6 bitki):**

| | Ortalama hata | En kötü |
|---|---|---|
| Normal yumuşatma | %5,5 | %7,9 ❌ |
| Akışı maskeli yumuşatma (Ahmet Eren'in önerisi) | %2,6 | %4,3 |
| **Önce türev, sonra maskeli yumuşatma (kullanılan)** | **%0,03** | **%0,07** ✅ |

Gerçek akışla düzgün büyümede hata < %1. M01 → M02 → M03 zincirinde (TV-L1) hata maskeli
yumuşatmayla %21/10/15/6'dan %16/8/10/4'e indi; kalan kısım M02 tarafında bilinen açık (strict xfail).

**3.4 Gerçek veri, KOMATSUNA bitki 1 (51 kare çifti, 4 saat arayla, ~9 günde alan 13 kat):**

| Yöntem | Ortalama (%/saat) | Referansa göre | Korelasyon |
|---|---|---|---|
| Referans (elle çizilmiş maske alanı) | 1,36 | – | – |
| M03 sınırdan (Green) | 1,26 | %7 düşük | 0,72 |
| M03 içeriden (diverjans) | 1,15 | %15 düşük | 0,58 |

Sınırdan ölçüm daha iyi (R01 gerçek veride de görüldü). Yeni yaprak açılması "var olanın genişlemesi"
olmadığı için ok haritası bunu göremiyor (bilinen sınır). Not: bu deneme Farnebäck akışıyla ve maskeli
yumuşatmadan önce yapıldı.

## 4. F04 – Erken su stresi alarmı

**Veri:** NC State mısır kuraklık seti (Zenodo 10991581). 4 bitki yan yana: 1 ve 3 sulanan, 2 ve 4
susuz (Banerjee ve ark. 2024). Güvenilir çift **2–3** (makale de bunu kullanıyor); 1 ve 4 kadraj
kenarında kesik. Kamera NGB (kırmızı yerine yakın kızılötesi) ve ray üzerinde tarama yapıyor.

**Renk referansı:** NGB kamerada ExG anlamsız olduğu için canlılık = (NIR − Mavi) / (NIR + Mavi)
(NDVI'nin bu kameraya uyarlanmış hali). Bitki maskesi bu haritadan Otsu eşiğiyle.

**Ölçüm:** Her bitki, gövdesini kadrajın ortasında gösteren tek kareden ölçülüyor; yalnızca gövdeye bağlı
parçalar sayılıyor (saksı yanındaki lekeler, kablolar atılıyor). Kameranın farklı yerden başladığı gün
otomatik bulunuyor; çekilmeyen bitki boş (NaN) bırakılıyor, uydurulmuyor. Aynı komut iki bilgisayarda
birebir aynı sayıları verdi (F05).

**Alarm kuralı:** Susuz bitkinin günlük büyümesi, aynı odadaki sulanan kontrol bitkisinin (1 − eşik) katının
altına **üst üste 2 gün** düşerse alarm (eşik 0,15). Kontrolle karşılaştırmak yaşla doğal yavaşlamayı ve
günlük ortam farklarını ortadan kaldırır. Renk alarmı aynı kuralla canlılığa uygulanıyor.

**Deneme 1 (kuraklık 1. gün başlıyor, 10 gün):** 2–3 çiftinde büyüme alarmı 2. gün; renk alarmı 10 günde
gelmedi. Ama kuraklık ilk gün başladığı için alarmın kuraklıktan mı yoksa bitkilerin doğal farkından mı
geldiği ayrılamıyordu.

**Deneme 3 (17–22 Aralık 2020, kuraklık 20 Aralık'ta başlıyor):** Kuraklık öncesinde çalan alarm
yanlış alarm sayıldı.

| Çift | Yüzde büyüme (Hafta 6) | Piksel büyüme (Hafta 7) |
|---|---|---|
| 2 susuz – 3 sulanan | 19 Aralık → **YANLIŞ ALARM** (kuraklık öncesi oranlar 0,39 ve 0,52) | Kuraklık öncesi oranlar 0,92 ve 0,99; alarm **22 Aralık** ✅ |
| 4 susuz – 1 sulanan | 22 Aralık | 21 Aralık |

- **Yanlış alarmın sebebi:** 17 Aralık'ta 3. bitki 2. bitkinin yarısından küçüktü (15 278 / 36 290 piksel).
  İkisi de aynı miktarda büyüdü (~7 000 piksel), ama bu küçük bitkide %50, büyük bitkide %19 ediyor.
  Yüzde karşılaştırması boy farkını "yavaşlama" sandı. Çözüm: günde kaç piksel büyüdüğünü karşılaştırmak
  (`gunluk_buyume_miktari`). İki yöntem de kodda duruyor (`--olcu piksel|yuzde`).
- Kuraklıktan sonra susuz 2. bitki küçülüyor (58 841 → 34 594 piksel), sulanan 3. bitki büyümeye devam ediyor.
- Renk alarmı 22 Aralık'a kadar gelmedi; büyüme alarmı renkten önce.

## 5. Sınırlar ve gelecek iş

- F04'teki "renkten en az 24 saat önce" şartı Deneme 3'te ölçülemiyor: kuraklıktan sonra yalnızca 2–3
  gün var ve renk alarmı hiç gelmedi. Tek deneme ve tek güvenilir çiftle F1 hesaplamak için örnek az.
- 4–1 çiftindeki 21 Aralık alarmını tamamlayan iki yavaş aralıktan ilki kuraklık öncesi (oran 0,82, sınır
  0,85'in hemen altında); bu alarm kısmen şansa bağlı. 22 Aralık'ta 1. bitkinin önüne yaprak giriyor.
- Piksel karşılaştırması büyük bitkiyi biraz kayırabilir; bitkiler çok farklı boydaysa boya göre düzeltme gerekir.
- Mısırda büyüme şimdilik yaprak alanından ölçülüyor; M03 diverjansıyla ölçmek gelecek iş (yan görünüm,
  yapraklar üst üste biniyor, R06).
- M02 → M03 zincirinde düzgün olmayan büyümede hata hâlâ %5'in üstünde (M02 bilinen açığı).

## 6. Kanıt

| Konu | Kod / test | PR |
|---|---|---|
| Diverjans, curl, sigma, Green, analyzer | `src/m03/kinematics.py`, `src/m03/analyzer.py`, `tests/test_m03_kinematics.py`, `test_m03_green.py`, `test_m03_analyzer.py` | #1, #4 |
| Stres alarmı v1, Deneme 1 | `src/m03/stres.py`, `tests/test_m03_stres.py`, `scripts/m03_misir_*.py` | #5 |
| Deneme 3, tek kare ölçümü, piksel yöntemi | `scripts/m03_misir_olcum_kare.py`, `scripts/m03_misir_stres.py`, `gunluk_buyume_miktari` | #9 |
| Maskeli yumuşatma (F03) | `_maskeli_yumusat`, `tests/test_m03_accuracy.py` (Ahmet Eren) | #11 |

Tüm proje testleri: 143 passed, 1 xfailed (M02 zinciri, bilinen açık).
