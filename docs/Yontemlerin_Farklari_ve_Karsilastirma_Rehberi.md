# Projedeki Tüm Yöntemlerin Farkları ve Karşılaştırma Rehberi

> **Amaç:** Danışman savunmada *"TV-L1, R03 DIS ve Farnebäck arasındaki fark ne? RAFT neden yok? Neden klasik renk veya 2B alan yöntemi kullanmadınız? İçeriden diverjans ile sınırdan Green'in farkı ne?"* diye sorduğunda her yöntemi hem **sade mantığıyla** hem de **projede ölçülmüş kesin sayılarıyla** kıyaslayabilmen için hazırlanmıştır.

---

# 1. Üç Optik Akış Motorunun Farkları (`TV-L1` vs `R03 DIS` vs `Farnebäck`)

## 1.1 Tek Cümlede Çalışma Mantıkları (Hoca "Aralarındaki Algoritmik Fark Ne?" Derse)

| Yöntem (GUI Adı) | Projedeki Rolü | Nasıl Çalışır? (Sade Mantık) | En Güçlü Yanı | En Zayıf Yanı |
|---|---|---|---|---|
| **`TV-L1`**<br>*(Dual TV-L1)* | **Ana Yöntem (Yöntem A)** | **Toplam Değişim (Total Variation) + $L_1$ normu** ile enerji minimize eder. Yaprağın kenarında hareket aniden değişse bile sınırı bulanıklaştırmaz (**kenar koruyucu / elastik**). | Yaprak örtüşmesinde (`R06`), keskin yaprak sınırlarında, yüksek çözünürlüklü damarlı yapraklarda ve hızlı dikleşmede (`Fittonia: 0` yanlış alarm) en güvenilir motor. | Işık değişimine tek başına çok duyarlıdır (`M01/M02` ışık eşitleme şarttır) ve düşük çözünürlüklü düz/desensiz yaprakların iç kısmında muhafazakâr kalıp büyümeyi eksik ölçebilir (`KOMATSUNA`). |
| **`R03 DIS`**<br>*(Dense Inverse Search)* | **Hızlı CPU Yedeği (Yöntem B / R03)** | Görüntüyü piramit katmanlarına böler; küçük yamalarla çok hızlı **ters yama araması** (*inverse search*) yapıp ardından yoğunlaştırarak tüm piksellere yayar. | **GPU olmadan CPU'da çok hızlı** (`TV-L1`'den `~2.4×` hızlı, `Aberystwyth` `p95 = 0.571 sn`) ve temiz/orta harekette çok düşük `EPE` (`0.098 px`) verir. | İki yaprak birbirinin üstüne zıt yönde bindiğinde (`> %40` yoğun örtüşme) yama yayılımı yüzünden üst yaprağın hareketini kenara sızdırır (`R06` testinde hata `+%88.7` artar). |
| **`Farnebäck`**<br>*(Polinom Açılımı)* | **Klasik Taban Çizgisi (Baseline)** | Her pikselin çevresini küçük bir **2. dereceden polinom** yüzeyi gibi modeller ve iki kare arasında bu polinomun ne kadar kaydığını hesaplar. | Çok hızlıdır ve **düşük çözünürlüklü, az desenli düz yapraklarda (`KOMATSUNA 190×166 px`)** komşuluk yumuşaklığı sayesinde maske taşıma ve toplam büyümede `TV-L1`'i geçer (`IoU = 0.923`, `Güven %73`). | Sabit pencere kullandığı için yaprak kenarlarını ve üst üste binen yaprakları birbirine karıştırır (**sızıntı**); yoğun örtüşmede (`+%38.7`) ve hızlı *Fittonia* dikleşmesinde (`0.58 sa` yanlış alarm) sapar. |

> **Peki `RAFT` (Derin Öğrenme) Neden Kullanılmadı? (`R03` Risk Planı)**
> Proje başlangıcında GPU gerektiren derin öğrenme modeli `RAFT` alternatif olarak değerlendirildi (`OptionalRAFTM02Engine` sözleşmesi kodda şeffaf tutuldu). Ancak taşınabilir, GPU'suz CPU dizüstü bilgisayarlarda `RAFT` hem ağır `PyTorch/CUDA` kurulumu gerektiriyor hem de `Q01 ≤ 1.80 sn/çift` bütçesini aşıyor. Bu yüzden şartnamedeki **`R03` B-Planı (`R03 DIS`)** ve **Yöntem A (`TV-L1`)** devreye alındı; ikisi de sıfır GPU ile `≤ 1.25 sn`'de çalışıyor.

---

## 1.2 Ölçülen Sayısal Kıyaslama Tablosu (Tüm Deney Ortamları)

| Deney / Veri Rejimi | `Farnebäck` (Baseline) | `TV-L1` (Yöntem A) | `R03 DIS` (Yöntem B) | Kazanan ve Sebebi |
|---|---|---|---|---|
| **1. Yapay Adil Karşılaştırma** (`48` çift, 6 senaryo — *Ahmet Eren*) | Ham `0.90` → Tam **`0.56 px`** (`p95 = 0.07 sn`) | Ham `2.19` → Tam **`0.42 px`** (`p = 0.0004`, `p95 = 1.14–1.21 sn`) | — | **`TV-L1 (TAM)`** — Tek başına zayıf ama bileşenlerle anlamlı biçimde üstün. |
| **2. Yüksek Çözünürlüklü Dokulu Yaprak** (`Aberystwyth test`, `380×380`) | Ham `0.754 px` (`MAE %21.55`); Tam `0.511 px` (`MAE %3.95`) | Saf `0.177 px` (`MAE %2.02`, `p95 1.356 sn`); Çok-ölçekli C-Planı **`MAE %1.30`** | Saf **`0.098 px`** (`MAE %1.72`, `p95 0.571 sn`, `2.37×` hızlı) | **`R03 DIS` (hız + temiz hareket)** ve **`TV-L1` (doku + kararlılık)**. |
| **3. Yoğun Yaprak Örtüşmesi (`> %40` alan, `R06`)** | Hata `+%38.66` bozuldu *(yerel pencere sızıntısı)* | **`%25.11 → %13.80` (`-%45.04` iyileşme)** | Hata `+%88.66` bozuldu *(yama yayılım sızıntısı)* | **Açık ara `TV-L1 + R06`** — Üst üste binen yaprakta güvenilir tek motor. |
| **4. Düşük Çözünürlüklü Düz Yaprak** (`Gerçek KOMATSUNA`, `190×166 px`, `295` çift — *Ahmet Eren*) | Maske taşıma **`IoU = 0.923`**, `r = 0.85`, büyüme **`3.33`** (gerçek `3.61`), `Güven %73` | Maske taşıma `IoU = 0.880`, `r = 0.52`, büyüme `1.90`, `Güven %41` | `Green %99.4`, `Güven %74` | **`Farnebäck (TAM)`** *(Wilcoxon `p < 10⁻⁴³`)* — Düz/desensiz küçük yaprakta polinom yumuşaklığı daha iyi. |
| **5. Hızlı Yaprak Dikleşmesi (Harici *Fittonia*, `3.5 sa` sulama canlanması)** | `0.58 sa`'te **yanlış stres alarmı** (`Φ = 1.99`) | **`0` yanlış alarm** (`Φ = 1.28 < 1.65`) | — | **`TV-L1`** — Hızlı turgor toparlanmasını kuraklık sanmıyor. |
| **6. `1024×1024` HD Hız Bütçesi (`Q01 ≤ 1.80 sn`)** | `1.224 sn` (`GEÇTİ`) | **`1.201 sn`** (`GEÇTİ`) | `1.246 sn` (`GEÇTİ`) | **3/3 GEÇTİ** — HD `LUT` + `0.5×` piramit hızlandırmasıyla hepsi bütçe altında. |

> **Hocaya Söyleyeceğin Altın Sentez Cümlesi:**
> *"Projemizin en önemli deneysel bulgularından biri **tek bir evrensel en iyi optik akış motoru olmadığıdır.** Yüksek çözünürlüklü dokulu yapraklarda, yoğun örtüşmede (`R06`) ve hızlı dikleşmede (`Fittonia`) `TV-L1` üstün; düşük çözünürlüklü düz yapraklı `KOMATSUNA`'da ise `Farnebäck (TAM)` üstün; hız kritik temiz serilerde `R03 DIS` en hızlı. Bu yüzden `PC GUI v2`'de üç motoru da tek tıkla ve `%100` deterministik `SHA-256` eşliğiyle sunuyoruz."*

---

# 2. Büyüme, Türev ve Erken Stres Yöntemlerinin Farkları

## 2.1 Klasik Renk İndeksleri (`ExG`, `NDVI`, Sararma) vs. Bizim Kinematik Yöntemimiz (`∇ · V`)

| Özellik | Klasik Renk / Klorofil Yöntemi | Bizim Kinematik Büyüme & Turgor Yöntemimiz |
|---|---|---|
| **Neye bakar?** | Yapraktaki yeşil rengin sarıya/kahverengiye dönmesine (klorofil yıkımı). | Yaprağın saatlik yüzey genişleme hızına (`∇ · V`), sirkadiyen salınıma ve 3B sarkmasına. |
| **Ne zaman uyarır?** | Hücre hasarı gözle görünür hale geldikten sonra (`48–144+` saat **geç**). | Turgor basıncı düşüp büyüme yavaşladığı ilk saatlerde (**`KOMATSUNA +56 sa`**, **`Mısır +6 gün / +144 sa`** erken). |
| **Doğal yaşlı sarı yaprakta ne yapar?** | Düzenli sulanan sağlıklı bitkide bile alttaki yaşlı sarı yaprağı görüp **yanlış kuraklık alarmı** verir. | Üst kanopi büyümeye devam ettiği için sağlıklı kontrolde **`0` yanlış alarm** verir. |

---

## 2.2 2B Maske Alanı Sayımı vs. 4B Derinlik & Eğim Düzeltmeli Kinematik (`ADR-03`)

- **2B Yöntemin Hatası:** Tek kameradan sadece 2B piksel sayarsan, yaprak kameraya doğru `12°` eğilip `10 mm` aşağı sarktığında projektif alan daraldığı için bunu **`%121.68` sahte küçülme** sanır.
- **Bizim 4B Yöntemimiz:** Akışla takip edilen noktanın derinlik değişimi (`Δz_Lag`) ve `RANSAC` yaprak düzlemi eğimi (`cos θ`) formüle eklenir:
  `div_gerçek = ∂u/∂x + ∂v/∂y + 2·Δz_Lag/(z_0·Δt) − Δ(ln cos θ)/Δt`
- **Sonuç:** Aynı `12°` eğilme + `10 mm` sarkma senaryosunda hata **`%121.68 → %1.08–%1.89`** seviyesine iner (`F03 ≤ %5.0`).

---

## 2.3 Yüzde (`%`) Büyüme vs. Piksel Miktarı Büyümesi *(Sinan'ın NC State Mısır Keşfi)*

- **Yüzde Büyüme (`ΔAlan / Alan`):** Kontrol bitkisi susuz bitkinin yarısı boyundayken (`15.3k px` vs `36.3k px`), ikisi de aynı gün `~7.000 px` büyüdüğünde küçük bitki `%50`, büyük bitki `%19` büyümüş gibi görünür → **kuraklık başlamadan önce (19 Aralık) yanlış alarm verir!**
- **Piksel Miktarı Büyümesi (`gunluk_buyume_miktari`):** İki bitkinin aynı gün ürettiği mutlak piksel alan artışı kıyaslanır → kuraklık öncesi oranlar `0.92` ve `0.99`'a düzelir, alarm tam kuraklık sonrası 22 Aralık'ta çalar (**güvenilir `2–3` çiftinde `F1 = 1.00`**).

---

## 2.4 İçeriden Diverjans (`∬ ∇·V dA`) vs. Sınırdan Poligonal Green (`∮ u dy − v dx`, `R01`)

- **İçeriden Diverjans:** Yaprağın içindeki her pikselde hız türevi alır. Yaprağın içi çok düz/dokusuzsa (`R01` senaryosu — iç `%75` sıfırlanırsa) içeride hareket göremediği için **ortanca `0` verir** ve büyümeyi kaçırır.
- **Sınırdan Poligonal Green (C-Planı):** Yalnızca yaprağın dış sınır çizgisinden (B-spline konturundan) dışarı taşan hareketi toplar. İç doku sıfır olsa bile yaprak dışarı doğru büyüdüğü için **doğru büyümeyi korur**.
- **Gerçek Veri Kanıtı (`KOMATSUNA` bitki 1, 51 çift):** Elle çizilmiş gerçek maske referansına (`1.36 %/sa`) kıyasla **sınırdan Green (`1.26 %/sa`, `%7` fark, `r = 0.72`)**, içeriden diverjanstan (`1.15 %/sa`, `%15` fark, `r = 0.58`) daha başarılı çıkmıştır.

---

## 2.5 Klasik Gauss Yumuşatma vs. Türev-Sonrası Maskeli Yumuşatma *(Sinan'ın `PR #11` Düzeltmesi)*

- **Klasik Gauss Yumuşatma:** Yaprağın kenarındaki pikselleri yumuşatırken hemen dışındaki **sıfır hareketli toprak piksellerini** de ortalamaya katar → düzgün olmayan büyümede en kötü hata **`%7.9`** (`F03 ≤ %5` ihlali).
- **Önce Türev, Sonra Maskeli Yumuşatma (`G*(h·m) / G*(m)`):** Önce merkezi fark (`np.gradient`) alınır, sonra yalnızca yaprak maskesi içindeki piksellerle normalize yumuşatma yapılır → en kötü hata **`%7.9 → %0.07`** (ortalama `%0.03`) düzeyine düşer.

---

## 2.6 Işık / Arka Plan Ön-İşleme Farkı: Ham Akış (`EXP-0`) vs. `M01+M02` Tam Hattı (`ABL-4 / TAM`)

| Konu | Önlemsiz (Ham) | Bizim Tam Hattımız | Ölçülen İyileşme |
|---|---|---|---|
| **Toprak Sınırı (`ADR-01`)** | Toprak dokusu yaprak kenarını frenler | `M01` `5 px` yumuşak toprak nötrleme + `M02` `bg_swap` + `2 px` erozyon | Sınır RMSE **`-%64.77`**; `TV-L1` Aberystwyth `MAE`: `%8.4 → %0.81` |
| **Büyük Sirkadiyen Hareket (`Tip-3`)** | `> 15 px` sıçramada doğrusal akış çöker (`EPE 7.12 px`) | Maskeden kaba-ince afin ön-hizalama (`compute_flow_prealigned`) | `EPE`: `7.12 → 0.83 px` (**`-%88.4`**) + `TV-L1` `~5×` hızlanır |
| **Gama / Işık Değişimi (`B2`)** | `TV-L1` tek başına çöker (`EPE 10.20 px` / `%617` hata) | `M01` Retinex+CLAHE & `M02` yerel kontrast (`norm`) | `EPE`: `10.20 → 0.53 px`; gama parlaklık sapması **`%0.178`** |
| **Örtüşme Güven Modu (`B3`)** | Tüm pikseller eşit alınır (`MAE %24.8`) | İkili (`binary`) ve Sürekli (`soft`, `PR #6`) ileri-geri güven + `R06` | `MAE`: `%24.8 → %4.75` (**`-%80.8`**); `soft` güven `AUSE: 0.152 → 0.098` |

---

# 3. Hızlı Karar Tablosu: Hoca "Hangi Durumda Hangi Yöntemi Seçersiniz?" Derse

| Senaryo | Seçilecek Yöntem | Neden? |
|---|---|---|
| Yüksek çözünürlüklü, damarlı yaprak + yaprak örtüşmesi var | **`TV-L1` + `R06`** | Kenar korur, `> %40` örtüşmede sızıntı yapmayan tek motor (`-%45` hata düşüşü). |
| Düşük çözünürlüklü, az desenli / düz yaprak (`KOMATSUNA`) | **`Farnebäck (TAM)`** | Polinom yumuşaklığı düz yüzeyde boşluk bırakmaz (`IoU 0.923`, `Güven %73`). |
| GPU'suz bilgisayarda çok hızlı ve temiz orta hareketli seri | **`R03 DIS`** | `TV-L1`'den `~2.4×` hızlı (`0.57 sn`), temiz harekette en düşük `EPE` (`0.098 px`). |
| Kamera 3B derinlik (`RGB-D`) veriyorsa | **4B Sahne Akışı (`ADR-03`)** | Eğilme ve sarkma kaynaklı `%121.7` sahte küçülmeyi `%1.08`'e indirir. |
| Yaprak içi çok düz/dokusuzsa (`R01`) | **Sınırdan Poligonal Green** | İçeride akış sıfırlansa bile dış sınır akısından doğru büyümeyi korur (`%7` fark). |
| Günlük (`Δt = 24 sa`) yan-görünüm mısır (boy farkı var) | **`γ = 0` + Piksel Alan Büyümesi** | Nyquist'e uyar, boy farkı kaynaklı yüzde yanılsamasını önler (`+6 gün`, `F1 = 1.00`). |
